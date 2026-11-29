#!/bin/bash

FILES="hsmc test/testenv.py test/graphs_test.py test/unit_test.py test/arduino_test.py test/arduino_make_test.py test/export_test.py test/plugin_test.py test/build_test.py test/session_test.py"
pylint --disable=I1101,C0301,W0703 $FILES
