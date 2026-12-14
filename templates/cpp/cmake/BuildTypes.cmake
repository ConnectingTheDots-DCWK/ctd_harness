# Template: cmake/BuildTypes.cmake. Source of truth: rules/lang-cpp.md ("Build types and flags").
#
# Four build types, and the flags for each, applied per target so vendored code
# never gets them:
#
#   Debug       -O0, full debug info, assertions; the debugger's build
#   Dev         -O2 with debug info and frame pointers; the daily build
#   Release     -O3, hardened, link-time optimised; what ships
#   Sanitizers  ASan + UBSan (MSVC: ASan), what the sanitiser presets build
#
# Usage, in the top-level CMakeLists.txt after project():
#
#   include(cmake/BuildTypes.cmake)
#   add_library(core ...)
#   ctd_configure_target(core)
#
# The warning set is the same in every build type: a warning that only Release
# shows is found late. CTD_WARNINGS_AS_ERRORS (off by default) is what CI turns
# on; consumers building this project are never forced into it.
#
# A repo adopting this with code that is not yet warning-clean moves the second
# warning group (conversions and casts) behind its own option until it is,
# rather than deleting it.

include_guard(GLOBAL)

set(CTD_BUILD_TYPES Debug Dev Release Sanitizers)

get_property(_ctd_multi_config GLOBAL PROPERTY GENERATOR_IS_MULTI_CONFIG)
if(_ctd_multi_config)
    set(CMAKE_CONFIGURATION_TYPES "${CTD_BUILD_TYPES}" CACHE STRING "Build types" FORCE)
else()
    if(NOT CMAKE_BUILD_TYPE)
        set(CMAKE_BUILD_TYPE Dev CACHE STRING "Build type" FORCE)
    endif()
    set_property(CACHE CMAKE_BUILD_TYPE PROPERTY STRINGS ${CTD_BUILD_TYPES})
    if(NOT CMAKE_BUILD_TYPE IN_LIST CTD_BUILD_TYPES)
        message(
            FATAL_ERROR "CMAKE_BUILD_TYPE '${CMAKE_BUILD_TYPE}' is not one of: ${CTD_BUILD_TYPES}")
    endif()
endif()

# Prebuilt dependencies (vcpkg's included) ship Debug and Release only. Dev links
# their Release build; Sanitizers their Debug build, whose MSVC runtime matches.
set(CMAKE_MAP_IMPORTED_CONFIG_DEV Release "")
set(CMAKE_MAP_IMPORTED_CONFIG_SANITIZERS Debug "")
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug,Sanitizers>:Debug>DLL")

option(CTD_WARNINGS_AS_ERRORS "Treat warnings in this project's own targets as errors (CI)" OFF)

include(CheckIPOSupported)
check_ipo_supported(RESULT _ctd_ipo OUTPUT _ctd_ipo_output LANGUAGES CXX)

function(ctd_configure_target target)
    string(MAKE_C_IDENTIFIER "${PROJECT_NAME}" _prefix)
    string(TOUPPER "${_prefix}" _prefix)

    set_target_properties(
        ${target}
        PROPERTIES COMPILE_WARNING_AS_ERROR ${CTD_WARNINGS_AS_ERRORS}
                   POSITION_INDEPENDENT_CODE ON
                   C_VISIBILITY_PRESET hidden
                   CXX_VISIBILITY_PRESET hidden
                   VISIBILITY_INLINES_HIDDEN ON)
    if(_ctd_ipo)
        set_property(TARGET ${target} PROPERTY INTERPROCEDURAL_OPTIMIZATION_RELEASE ON)
    endif()

    # <PROJECT>_DEBUG_BUILD, <PROJECT>_DEV_BUILD, <PROJECT>_RELEASE_BUILD, <PROJECT>_SANITIZERS_BUILD
    target_compile_definitions(${target} PRIVATE "${_prefix}_$<UPPER_CASE:$<CONFIG>>_BUILD")

    if(MSVC)
        target_compile_options(
            ${target}
            PRIVATE /W4
                    /permissive-
                    /Zc:preprocessor
                    /Zc:__cplusplus
                    /w14265 # class has virtual functions but a non-virtual destructor
                    /w14640 # thread-unsafe static member initialisation
                    /w14826 # sign-extending conversion
                    /w14928 # illegal copy-initialisation
                    $<$<CONFIG:Dev>:/O2
                    /Ob1
                    /Zi>
                    $<$<CONFIG:Release>:/sdl
                    /guard:cf>
                    # No /RTC1 here: it is incompatible with /fsanitize=address.
                    $<$<CONFIG:Sanitizers>:/fsanitize=address
                    /Od
                    /Zi>)
        target_link_options(
            ${target} PRIVATE $<$<CONFIG:Dev>:/DEBUG> $<$<CONFIG:Release>:/guard:cf>
            $<$<CONFIG:Sanitizers>:/DEBUG /INCREMENTAL:NO>)
        return()
    endif()

    # GCC, Clang, AppleClang and Emscripten (whose compiler id is Clang).
    target_compile_options(
        ${target}
        PRIVATE -Wall
                -Wextra
                -Wpedantic
                -Wformat=2
                -Wshadow
                -Wundef
                -Wcast-qual
                -Wdouble-promotion
                -Wconversion
                -Wsign-conversion
                $<$<COMPILE_LANGUAGE:CXX>:-Wnon-virtual-dtor
                -Woverloaded-virtual
                -Wold-style-cast>
                $<$<CONFIG:Dev>:-O2
                -g
                -fno-omit-frame-pointer>
                $<$<CONFIG:Sanitizers>:-O1
                -g
                -fno-omit-frame-pointer
                -fno-optimize-sibling-calls
                -fsanitize=address,undefined
                -fno-sanitize-recover=undefined>)
    target_link_options(${target} PRIVATE $<$<CONFIG:Sanitizers>:-fsanitize=address,undefined>)

    if(EMSCRIPTEN)
        target_link_options(
            ${target} PRIVATE $<$<CONFIG:Debug,Sanitizers>:-sASSERTIONS=2 -sSTACK_OVERFLOW_CHECK=2>
            $<$<CONFIG:Debug>:-sSAFE_HEAP=1> $<$<CONFIG:Dev>:-sASSERTIONS=1>)
        return()
    endif()

    # Native hardening. _FORTIFY_SOURCE is undefined first because some distribution
    # compilers predefine it at another level; this way the level is ours.
    target_compile_options(
        ${target} PRIVATE $<$<CONFIG:Release>:-fstack-protector-strong -U_FORTIFY_SOURCE
                          -D_FORTIFY_SOURCE=2> $<$<CONFIG:Dev>:-fstack-protector-strong>)
    if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
        target_link_options(${target} PRIVATE $<$<CONFIG:Release>:LINKER:-z,relro,-z,now>)
    endif()
endfunction()
