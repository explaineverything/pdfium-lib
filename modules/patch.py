import os
import re

from pygemstones.io import file as f
from pygemstones.util import log as l


# -----------------------------------------------------------------------------
def apply_shared_library(target):
    source_dir = os.path.join("build", target, "pdfium")
    source_file = os.path.join(source_dir, "BUILD.gn")

    original_content = 'component("pdfium") {'
    has_content = f.file_has_content(source_file, original_content)

    if has_content:
        new_content = 'shared_library("pdfium") {'
        f.replace_in_file(source_file, original_content, new_content)
        l.bullet("Applied: shared library", l.GREEN)
    else:
        l.bullet("Skipped: shared library", l.PURPLE)


# -----------------------------------------------------------------------------
def apply_public_headers(target):
    source_dir = os.path.join("build", target, "pdfium")
    public_dir = os.path.join(source_dir, "public")

    # Removes the first component build guard from public/fpdfview.h.
    source_file = os.path.join(public_dir, "fpdfview.h")

    original_content = "#if defined(COMPONENT_BUILD)\n// FPDF_EXPORT should be consistent with |export| in the pdfium_fuzzer\n// template in testing/fuzzers/BUILD.gn."
    has_content = f.file_has_content(source_file, original_content)

    if has_content:
        f.replace_in_file(source_file, original_content, "")
        l.bullet("Applied: public headers (p1)", l.GREEN)
    else:
        l.bullet("Skipped: public headers (p1)", l.PURPLE)

    # Removes the second component build guard from public/fpdfview.h.
    source_file = os.path.join(public_dir, "fpdfview.h")

    original_content = "#else\n#define FPDF_EXPORT\n#endif  // defined(COMPONENT_BUILD)"
    has_content = f.file_has_content(source_file, original_content)

    if has_content:
        f.replace_in_file(source_file, original_content, "")
        l.bullet("Applied: public headers (p2)", l.GREEN)
    else:
        l.bullet("Skipped: public headers (p2)", l.PURPLE)


# -----------------------------------------------------------------------------
# Returns the directory where the windows sdk is installed.
def get_windows_sdk_dir():
    return os.environ.get(
        "WindowsSdkDir",
        os.path.join("C:\\", "Program Files (x86)", "Windows Kits", "10"),
    )


# -----------------------------------------------------------------------------
# Returns the newest usable windows sdk version installed, or None when there is none.
def find_installed_windows_sdk_version(sdk_dir=None):
    if not sdk_dir:
        sdk_dir = get_windows_sdk_dir()

    include_dir = os.path.join(sdk_dir, "Include")

    if not os.path.isdir(include_dir):
        return None

    versions = []

    for name in os.listdir(include_dir):
        parts = name.split(".")

        # A version only counts when it carries the headers the build looks for.
        if not os.path.isdir(os.path.join(include_dir, name, "um")):
            continue

        if all(part.isdigit() for part in parts):
            versions.append((tuple(int(part) for part in parts), name))

    if not versions:
        return None

    return max(versions)[1]


# -----------------------------------------------------------------------------
# Points the pinned windows sdk version at one that is installed.
def apply_windows_sdk_version(target):
    # Chromium pins the sdk version it ships with and hands it to vcvarsall, so any other version fails before compiling.
    version = find_installed_windows_sdk_version()

    if not version:
        l.bullet("Skipped: windows sdk version", l.PURPLE)
        return

    build_dir = os.path.join("build", target, "pdfium", "build")

    source_files = [
        os.path.join(build_dir, "vs_toolchain.py"),
        os.path.join(build_dir, "toolchain", "win", "setup_toolchain.py"),
    ]

    new_content = "SDK_VERSION = '{0}'".format(version)

    for source_file in source_files:
        name = os.path.basename(source_file)
        found = re.search(r"SDK_VERSION = '[\d.]+'", f.get_file_contents(source_file))

        if not found or found.group(0) == new_content:
            l.bullet("Skipped: windows sdk version ({0})".format(name), l.PURPLE)
            continue

        f.replace_in_file(source_file, found.group(0), new_content)
        l.bullet(
            "Applied: windows sdk version {0} ({1})".format(version, name), l.GREEN
        )


# -----------------------------------------------------------------------------
# Returns every windows api level the installed sdk defines, mapped to its numeric value.
def find_installed_windows_ntddi_versions(sdk_dir=None):
    if not sdk_dir:
        sdk_dir = get_windows_sdk_dir()

    version = find_installed_windows_sdk_version(sdk_dir)

    if not version:
        return {}

    header = os.path.join(sdk_dir, "Include", version, "shared", "sdkddkver.h")

    if not os.path.isfile(header):
        return {}

    found = re.findall(
        r"#define\s+(NTDDI_WIN\w+)\s+(0x[0-9A-Fa-f]+)", f.get_file_contents(header)
    )

    return {name: int(value, 16) for name, value in found}


# -----------------------------------------------------------------------------
# Points the pinned windows api level at one the installed sdk defines.
def apply_windows_ntddi_version(target):
    # An sdk that does not define the pinned level expands it to zero, and the version guards then hide the declarations the build needs.
    versions = find_installed_windows_ntddi_versions()

    if not versions:
        l.bullet("Skipped: windows ntddi version", l.PURPLE)
        return

    source_file = os.path.join(
        "build", target, "pdfium", "build", "config", "win", "BUILD.gn"
    )

    found = re.search(r'"NTDDI_VERSION=(NTDDI_\w+)"', f.get_file_contents(source_file))

    if not found:
        l.bullet("Skipped: windows ntddi version", l.PURPLE)
        return

    if found.group(1) in versions:
        l.bullet("Skipped: windows ntddi version", l.PURPLE)
        return

    newest = max(versions, key=versions.get)

    f.replace_in_file(source_file, found.group(0), '"NTDDI_VERSION={0}"'.format(newest))

    l.bullet("Applied: windows ntddi version {0}".format(newest), l.GREEN)


# -----------------------------------------------------------------------------
def apply_freetype_symbol_hiding(target):
    """
    Hide FreeType symbols in Pdfium to prevent runtime conflicts with Skia's FreeType.

    Problem: Both Skia and Pdfium statically link their own copies of FreeType.
    When both libraries are loaded in the same process (e.g., Android app), the
    dynamic linker may resolve Skia's FreeType function calls to Pdfium's FreeType
    implementation instead of Skia's own.

    Impact: Pdfium's FreeType lacks PNG support (no libpng) which Skia needs for
    rendering color emoji (CBDT/CBLC tables). This causes emoji to appear as blank
    spaces when Skia tries to render them but gets Pdfium's FreeType instead.

    Solution: Hide all FreeType symbols from Pdfium's export table by:
    1. Changing FT_PUBLIC_FUNCTION_ATTRIBUTE from visibility("default") to
       visibility("hidden") in FreeType's public-macros.h header
    2. Adding -fvisibility=hidden compiler flag to ensure all symbols are hidden

    This ensures the dynamic linker cannot resolve to Pdfium's FreeType symbols,
    allowing Skia to correctly use its own FreeType with PNG support for emoji.
    """
    source_dir = os.path.join("build", target, "pdfium")

    # Patch 1: Change FreeType visibility attribute in public-macros.h
    source_file = os.path.join(
        source_dir,
        "third_party",
        "freetype",
        "src",
        "include",
        "freetype",
        "config",
        "public-macros.h"
    )

    original_content = '''  /* gcc, clang */
#elif ( defined( __GNUC__ ) && __GNUC__ >= 4 ) || defined( __clang__ )
#define FT_PUBLIC_FUNCTION_ATTRIBUTE \\
          __attribute__(( visibility( "default" ) ))'''
    has_content = f.file_has_content(source_file, original_content)

    if has_content:
        new_content = '''  /* gcc, clang */
#elif ( defined( __GNUC__ ) && __GNUC__ >= 4 ) || defined( __clang__ )
#define FT_PUBLIC_FUNCTION_ATTRIBUTE \\
          __attribute__(( visibility( "hidden" ) ))'''
        f.replace_in_file(source_file, original_content, new_content)
        l.bullet("Applied: freetype symbol hiding (p1)", l.GREEN)
    else:
        l.bullet("Skipped: freetype symbol hiding (p1)", l.PURPLE)

    # Patch 2: Add visibility flags to BUILD.gn
    source_file = os.path.join(source_dir, "third_party", "BUILD.gn")

    original_content = '''  config("freetype_private_config") {
    if (is_clang) {
      # Multiple functions in freetype/src/src/truetype/ttobjs.h are unused.
      cflags = [ "-Wno-unused-function" ]
    }
  }'''
    has_content = f.file_has_content(source_file, original_content)

    if has_content:
        new_content = '''  config("freetype_private_config") {
    # Hide FreeType symbols to prevent conflicts with Skia's FreeType
    cflags = [ "-fvisibility=hidden" ]
    if (is_clang) {
      # Multiple functions in freetype/src/src/truetype/ttobjs.h are unused.
      cflags += [ "-Wno-unused-function" ]
    }
  }'''
        f.replace_in_file(source_file, original_content, new_content)
        l.bullet("Applied: freetype symbol hiding (p2)", l.GREEN)
    else:
        l.bullet("Skipped: freetype symbol hiding (p2)", l.PURPLE)


# -----------------------------------------------------------------------------
def apply_export_list(target):
    """
    Promethean: export only the pdfium functions our code uses (one list for all platforms, kept in our repo:
    third_party/core/pdfium/exports.txt, passed as EE_PDFIUM_EXPORTS=<path>). Everything else becomes local, so the
    linker drops the code those functions don't need and pdfium's bundled libraries never clash with Skia's.

    Android and Linux: GNU version script. macOS: -exported_symbols_list (names with a leading underscore).
    The list file is written again on every run (it may change); BUILD.gn is changed once.
    """
    list_path = os.environ.get("EE_PDFIUM_EXPORTS", "")

    # Without the variable (e.g. this fork's GitHub workflows) the library exports pdfium's whole API, as upstream.
    # Our builds set it; the update steps in our repo's pdfium README check for "Applied: export list".
    if not list_path:
        l.bullet("Skipped: export list (EE_PDFIUM_EXPORTS not set, exporting the whole API)", l.PURPLE)
        return

    if not os.path.isfile(list_path):
        l.e("EE_PDFIUM_EXPORTS must point to third_party/core/pdfium/exports.txt of our repo: {0}".format(list_path))

    with open(list_path) as list_file:
        names = [
            line.strip()
            for line in list_file
            if line.strip() and not line.strip().startswith("#")
        ]

    if not names:
        l.e("EE_PDFIUM_EXPORTS lists no functions: {0}".format(list_path))

    source_dir = os.path.join("build", target, "pdfium")

    if target == "macos":
        export_file = "ee_pdfium_exports.txt"
        content = "".join("_{0}\n".format(name) for name in names)
        flag = '"-Wl,-exported_symbols_list," + rebase_path("//{0}", root_build_dir)'.format(export_file)
    else:
        export_file = "ee_pdfium_exports.lst"
        content = "{\n  global:\n" + "".join("    {0};\n".format(name) for name in names) + "  local:\n    *;\n};\n"
        flag = '"-Wl,--version-script=" + rebase_path("//{0}", root_build_dir)'.format(export_file)

    with open(os.path.join(source_dir, export_file), "w") as export_out:
        export_out.write(content)

    l.bullet("Applied: export list ({0} functions)".format(len(names)), l.GREEN)

    source_file = os.path.join(source_dir, "BUILD.gn")
    original_content = 'shared_library("pdfium") {\n  output_name = "pdfium"\n'

    if f.file_has_content(source_file, original_content) and not f.file_has_content(source_file, export_file):
        new_content = (
            original_content
            + '  inputs = [ "//{0}" ]\n'.format(export_file)
            + "  ldflags = [ {0} ]\n".format(flag)
        )
        f.replace_in_file(source_file, original_content, new_content)
        l.bullet("Applied: export list (BUILD.gn)", l.GREEN)
    else:
        l.bullet("Skipped: export list (BUILD.gn)", l.PURPLE)


# -----------------------------------------------------------------------------
def apply_android_library_name(target):
    """
    Promethean: name the Android library libeepdfium.so (also its soname) instead of libpdfium.so. Android has its own
    /system/lib64/libpdfium.so (used by libhwui.so); a plain executable that loads ours first (e.g. our tests run with
    adb from /data/local/tmp) makes the system libraries use ours, which exports only our functions, so linking fails
    (e.g. FPDFPage_Delete referenced by libhwui.so). Apps are not affected (their libraries load in their own linker
    namespace), but a distinct name avoids the clash everywhere. Runs after apply_export_list (which matches the
    original output_name).
    """
    source_file = os.path.join("build", target, "pdfium", "BUILD.gn")
    original_content = 'shared_library("pdfium") {\n  output_name = "pdfium"\n'
    new_content = 'shared_library("pdfium") {\n  output_name = "eepdfium"\n'

    if f.file_has_content(source_file, original_content):
        f.replace_in_file(source_file, original_content, new_content)
        l.bullet("Applied: library name libeepdfium.so", l.GREEN)
    else:
        l.bullet("Skipped: library name libeepdfium.so", l.PURPLE)
