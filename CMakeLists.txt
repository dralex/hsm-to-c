# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The build: the Debian package of the generator, its platforms, its commands
#  and its editor plugin; the tests
#
#  Copyright (C) 2026 Alexey Fedoseev <aleksey@fedoseev.net>
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program. If not, see https://www.gnu.org/licenses/
#
#  -----------------------------------------------------------------------------

cmake_minimum_required(VERSION 3.16)

# nothing is compiled: the package is Python and the platform sources
project(hsm-to-c VERSION 0.2.0 LANGUAGES NONE)

# the place of the pure Python modules on Debian
set(PYTHON_INSTALL_DIR "lib/python3/dist-packages" CACHE STRING
    "the directory of the modules under the prefix")
set(PLATFORM_INSTALL_DIR "share/hsm-to-c/platforms")
# the system plugin folder of CyberiadaPro
set(PLUGIN_INSTALL_DIR "share/cyberiada-pro/plugins/hsm-to-c")
set(DOC_INSTALL_DIR "share/doc/python3-hsm-to-c")
# the package directories do not follow the umask of the build
set(CMAKE_INSTALL_DEFAULT_DIRECTORY_PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE
    GROUP_READ GROUP_EXECUTE WORLD_READ WORLD_EXECUTE)

install(DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/hsmc
        DESTINATION ${PYTHON_INSTALL_DIR}
        FILES_MATCHING PATTERN "*.py"
        PATTERN "__pycache__" EXCLUDE)
install(DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/platforms/
        DESTINATION ${PLATFORM_INSTALL_DIR})

# the commands, as the wheel's entry points make them
foreach(command_function "hsmc-gencode;gencode" "hsmc-build;build" "hsmc-export;export"
                         "hsmc-check;check" "hsmc-new;new")
  list(GET command_function 0 command)
  list(GET command_function 1 function)
  file(WRITE ${CMAKE_CURRENT_BINARY_DIR}/${command}
       "#!/usr/bin/python3\nimport sys\nfrom hsmc.cli import ${function}\nsys.exit(${function}())\n")
  install(PROGRAMS ${CMAKE_CURRENT_BINARY_DIR}/${command} DESTINATION bin)
endforeach()

install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/editor-plugin/plugin.json
        DESTINATION ${PLUGIN_INSTALL_DIR})
install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/editor-plugin/i18n/ru.json
        DESTINATION ${PLUGIN_INSTALL_DIR}/i18n)
install(DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/editor-plugin/icons
        DESTINATION ${PLUGIN_INSTALL_DIR})
# the descriptions of the platforms, for the projects of the editor
install(DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/platforms
        DESTINATION ${PLUGIN_INSTALL_DIR}
        FILES_MATCHING PATTERN "platform.json")

install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/ChangeLog.md
              ${CMAKE_CURRENT_SOURCE_DIR}/README.md
              ${CMAKE_CURRENT_SOURCE_DIR}/LICENSE
        DESTINATION ${DOC_INSTALL_DIR})
# the machine-readable (DEP-5) copyright, where the Debian policy wants it
install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/debian-copyright
        DESTINATION ${DOC_INSTALL_DIR} RENAME copyright)
install(FILES ${CMAKE_CURRENT_SOURCE_DIR}/docs/ARCHITECTURE.md
              ${CMAKE_CURRENT_SOURCE_DIR}/docs/SPECIFICATION.md
              ${CMAKE_CURRENT_SOURCE_DIR}/docs/COMMENTS.md
              ${CMAKE_CURRENT_SOURCE_DIR}/docs/INSTALL.md
        DESTINATION ${DOC_INSTALL_DIR}/docs)

# the tests need hsmd and the CyberiadaML module in this Python, cc and make;
# the Arduino test is skipped without an Uno toolchain (arduino-cli, the
# Ubuntu packages), the micro:bit test without gcc-arm-none-eabi (its emulator
# runs without qemu-system-arm), the editor part of the plugin test without
# CyberiadaPro
find_package(Python3 3.8 COMPONENTS Interpreter)
if(Python3_FOUND)
  enable_testing()
  foreach(suite "unit;unit_test.py" "diagrams;graphs_test.py" "build;build_test.py"
          "session;session_test.py" "arduino;arduino_test.py" "export;export_test.py"
          "plugin;plugin_test.py" "microbit;microbit_test.py")
    list(GET suite 0 name)
    list(GET suite 1 script)
    add_test(NAME ${name}
             COMMAND ${Python3_EXECUTABLE} -B ${script}
             WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/test)
  endforeach()
  set_tests_properties(arduino microbit PROPERTIES SKIP_RETURN_CODE 77)
endif()

# optional per-release suffix (e.g. ubuntu2404) for the package version
set(DISTRO_TAG "" CACHE STRING "distribution suffix appended to the package version")
configure_file("${PROJECT_SOURCE_DIR}/HsmToCPackOptions.cmake.in"
               "${PROJECT_BINARY_DIR}/HsmToCPackOptions.cmake"
               @ONLY)
set(CPACK_PROJECT_CONFIG_FILE "${PROJECT_BINARY_DIR}/HsmToCPackOptions.cmake")

include(CPack)
