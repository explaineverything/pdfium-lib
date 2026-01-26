import os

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

    # file: public/fpdfview.h (p1)
    source_file = os.path.join(public_dir, "fpdfview.h")

    original_content = "#if defined(COMPONENT_BUILD)\n// FPDF_EXPORT should be consistent with |export| in the pdfium_fuzzer\n// template in testing/fuzzers/BUILD.gn."
    has_content = f.file_has_content(source_file, original_content)

    if has_content:
        f.replace_in_file(source_file, original_content, "")
        l.bullet("Applied: public headers (p1)", l.GREEN)
    else:
        l.bullet("Skipped: public headers (p1)", l.PURPLE)

    # file: public/fpdfview.h (p2)
    source_file = os.path.join(public_dir, "fpdfview.h")

    original_content = "#else\n#define FPDF_EXPORT\n#endif  // defined(COMPONENT_BUILD)"
    has_content = f.file_has_content(source_file, original_content)

    if has_content:
        f.replace_in_file(source_file, original_content, "")
        l.bullet("Applied: public headers (p2)", l.GREEN)
    else:
        l.bullet("Skipped: public headers (p2)", l.PURPLE)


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
