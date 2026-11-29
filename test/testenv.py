# -----------------------------------------------------------------------------
#  HSM-to-C conversion tool
#
#  The test environment: this repository and the dispatcher modules on the path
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

"""The modules of this repository come first; hsmd is the installed one or,
when it is missing or too old, the sibling tree ../hsm-dispatcher-py. The
paths hold for the programs the tests start too."""

import importlib.util
import os
import sys

TEST_DIR = os.path.dirname(os.path.abspath(__file__))
REPOSITORY = os.path.dirname(TEST_DIR)
DISPATCHER = os.path.join(os.path.dirname(REPOSITORY), 'hsm-dispatcher-py')
# the module of hsmd this tool needs, the first release with it
DISPATCHER_MODULE = 'hsmd.conventions'
DISPATCHER_VERSION = '0.2.2'


def _usable():
    try:
        return importlib.util.find_spec(DISPATCHER_MODULE) is not None
    except ImportError:
        return False


PATHS = [REPOSITORY]
sys.path[:0] = PATHS
if not _usable() and os.path.isdir(DISPATCHER):
    PATHS.append(DISPATCHER)
    sys.path.insert(1, DISPATCHER)
    sys.modules.pop('hsmd', None)
os.environ['PYTHONPATH'] = os.pathsep.join(
    PATHS + [p for p in os.environ.get('PYTHONPATH', '').split(os.pathsep) if p])

if not _usable():
    FOUND = importlib.util.find_spec('hsmd')
    sys.exit('{}: install hsm-dispatcher-py {} or later, or put its source tree beside '
             'this repository'.format(
                 'the hsmd in {} has no {}'.format(os.path.dirname(FOUND.origin), DISPATCHER_MODULE)
                 if FOUND else 'no hsmd', DISPATCHER_VERSION))
