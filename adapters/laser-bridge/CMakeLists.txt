# lux-laser-bridge: the program Lux runs to reach laser controllers (ADR 0004).
#
#   cmake -S adapters/laser-bridge -B target/laser-bridge -DCMAKE_BUILD_TYPE=Release
#   cmake --build target/laser-bridge --config Release --parallel
cmake_minimum_required(VERSION 3.18)
project(lux-laser-bridge LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# Pinned so every build drives lasers with the same, tested Libera.
set(LUX_LIBERA_COMMIT 4f12bd4e2b7c1cf83f93568133ba00dfd0cad35d CACHE STRING "libera-laser commit to build")

# Libera options. Plugins load third-party native code at run time, so they
# stay off unless you ask for them.
option(LIBERA_ENABLE_PLUGINS "Load Libera controller plugins" OFF)
set(BUILD_TESTING OFF CACHE BOOL "" FORCE)
set(LIBERA_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(LIBERA_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
if (WIN32)
  # Windows has no system libusb; Libera ships one.
  set(LIBERA_USE_BUNDLED_LIBUSB ON CACHE BOOL "" FORCE)
endif()

include(FetchContent)
FetchContent_Declare(libera
  GIT_REPOSITORY https://github.com/sebleedelisle/libera-laser.git
  GIT_TAG ${LUX_LIBERA_COMMIT})
FetchContent_MakeAvailable(libera)

add_executable(lux-laser-bridge main.cpp)
target_link_libraries(lux-laser-bridge PRIVATE libera-core)
if (MSVC)
  target_compile_options(lux-laser-bridge PRIVATE /W4)
else()
  target_compile_options(lux-laser-bridge PRIVATE -Wall -Wextra)
endif()

if (WIN32)
  # USB lasers need libusb next to the program.
  add_custom_command(TARGET lux-laser-bridge POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
      "${LIBERA_BUNDLED_LIBUSB_DLL_DIR_RELEASE}/libusb-1.0.dll"
      $<TARGET_FILE_DIR:lux-laser-bridge>)
endif()
