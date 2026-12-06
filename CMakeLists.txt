cmake_minimum_required(VERSION 3.21)
project(dualsense_vicehook CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Point these at the SDK and the folder with ViceHook.dll/lib.
set(VICEHOOK_ROOT "$ENV{VICEHOOK_ROOT}" CACHE PATH "ViceHook SDK root")
set(VICEHOOK_MODS "$ENV{VICEHOOK_MODS}" CACHE PATH "folder with ViceHook.dll (MinGW)")

# src/payload.h is generated from the user's data.rpf by tools/build_mod.py.
if(NOT EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/src/payload.h")
    message(FATAL_ERROR "src/payload.h is missing. Run:\n"
                        "  python3 tools/build_mod.py --data-rpf <your data.rpf>")
endif()

add_library(dualsense_input SHARED src/dualsense_input.cpp)
target_include_directories(dualsense_input PRIVATE "${VICEHOOK_ROOT}/sdk/inc" "${CMAKE_CURRENT_SOURCE_DIR}/src")
target_compile_definitions(dualsense_input PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN)
set_target_properties(dualsense_input PROPERTIES SUFFIX ".asi" PREFIX "")

if(MSVC)
    target_compile_options(dualsense_input PRIVATE /W4 /EHa)
    target_link_libraries(dualsense_input PRIVATE "${VICEHOOK_ROOT}/ViceHook.lib")
else()
    target_compile_options(dualsense_input PRIVATE -Wall -Wextra -Wno-unused-parameter
                                                    -fno-exceptions -fno-rtti)
    target_link_libraries(dualsense_input PRIVATE "-L${VICEHOOK_MODS}" "-l:ViceHook.dll")
    target_link_options(dualsense_input PRIVATE -static-libgcc -static-libstdc++)
endif()
