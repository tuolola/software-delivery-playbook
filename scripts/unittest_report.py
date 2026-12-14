"""Minimal standard-library unittest adapter for verified, local projects without a JUnit exporter."""

from __future__ import annotations

import argparse
import importlib.util
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from checkpoints import load_plan
from studio_lab import ROOT


class Result(unittest.TextTestResult):
    """Share only test names and outcomes. Leave details in the local test console."""

    def startTestRun(self):
        self.successes = set()

    def addSuccess(self, test):
        super().addSuccess(test)
        self.successes.add(test.id())


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item.id()


def booking_suite():
    if load_plan(Path.cwd())[0]["profile"] != "booking":
        raise ValueError("只能对生成的本机预约演练使用 --booking")
    spec = importlib.util.spec_from_file_location("booking_http", ROOT / "tests/test_booking.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.SAMPLE = Path.cwd() / "studio"
    return unittest.defaultTestLoader.loadTestsFromModule(module)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--booking", action="store_true", help="从当前演练项目的 studio 打包并运行 HTTP 测试")
    group.add_argument("--tests", type=Path, help="项目中受信任的 unittest 测试目录")
    parser.add_argument("--junit", type=Path, required=True)
    args = parser.parse_args()
    if args.booking:
        suite = booking_suite()
    else:
        sys.path.insert(0, str(Path.cwd()))
        suite = unittest.defaultTestLoader.discover(str(args.tests))
    names = list(flatten(suite))
    result = unittest.TextTestRunner(resultclass=Result, verbosity=2).run(suite)
    xml = ET.Element("testsuite", tests=str(len(names)))
    for name in names:
        case = ET.SubElement(xml, "testcase", name=name)
        if name not in result.successes:
            ET.SubElement(case, "skipped" if result.wasSuccessful() else "failure")
    with args.junit.open("xb") as file:
        ET.ElementTree(xml).write(file, encoding="utf-8", xml_declaration=True)
    return int(not (names and len(names) == len(set(names)) == result.testsRun
                    and result.wasSuccessful() and not result.skipped and not result.expectedFailures))


if __name__ == "__main__":
    sys.exit(main())
