# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import json
import subprocess
import unittest
from unittest.mock import AsyncMock, call, patch

from coverage_analytics.ios import create_simulator, get_ios_device


def runtime(version, devices, *, available=True, platform="iOS"):
    return {
        "version": version,
        "identifier": f"com.apple.CoreSimulator.SimRuntime.{platform}-{version.replace('.', '-')}",
        "isAvailable": available,
        "supportedDeviceTypes": [
            {"productFamily": family, "identifier": identifier}
            for family, identifier in devices
        ],
    }


class GetIosDeviceTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_match_precedes_partial_match(self):
        ctx = AsyncMock()
        ctx.execute.return_value = json.dumps([
            {"name": "iPhone 17 Pro", "identifier": "partial", "available": True, "simulator": True},
            {"name": "iPhone 17", "identifier": "exact", "available": True, "simulator": True},
        ])
        self.assertEqual(await get_ios_device(ctx, "iPhone 17", is_sim=True), "exact")
        ctx.execute.assert_awaited_once_with(["xcrun", "xcdevice", "list"])

    async def test_partial_match_and_unavailable_devices(self):
        ctx = AsyncMock()
        ctx.execute.return_value = json.dumps([
            {"name": "iPhone 17", "identifier": "unavailable", "available": False, "simulator": True},
            {"name": "iPhone 17 Pro", "identifier": "simulator", "available": True, "simulator": True},
        ])
        with self.assertLogs("coverage_analytics.ios", level="WARNING"):
            self.assertEqual(await get_ios_device(ctx, "iPhone", is_sim=True), "simulator")
        with self.assertRaisesRegex(RuntimeError, "No available iOS simulators"):
            await get_ios_device(ctx, "iPhone", is_sim=True, exact_match_only=True)


class CreateSimulatorTests(unittest.TestCase):
    @patch("coverage_analytics.ios.subprocess.run")
    def test_selects_newest_available_ios_runtime_with_iphone(self, run):
        runtimes = [
            runtime("26.9", [("iPhone", "older")]),
            runtime("26.10", [("iPad", "tablet"), ("iPhone", "phone"), ("iPhone", "other")]),
            runtime("27.0", [("iPhone", "unavailable")], available=False),
            runtime("28.0", [("iPad", "tablet")]),
            runtime("29.0", [("iPhone", "watch")], platform="watchOS"),
        ]
        run.side_effect = [
            subprocess.CompletedProcess([], 0, stdout=json.dumps({"runtimes": runtimes})),
            subprocess.CompletedProcess([], 0, stdout="created-udid\n"),
        ]
        self.assertEqual(create_simulator(), "created-udid")
        self.assertEqual(run.call_args_list, [
            call(["xcrun", "simctl", "list", "runtimes", "--json"],
                 stdout=subprocess.PIPE, text=True, check=True),
            call(["xcrun", "simctl", "create", "Coverage CI iPhone", "phone",
                  "com.apple.CoreSimulator.SimRuntime.iOS-26-10"],
                 stdout=subprocess.PIPE, text=True, check=True),
        ])

    @patch("coverage_analytics.ios.subprocess.run")
    def test_no_compatible_runtime_fails_without_creating_device(self, run):
        run.return_value = subprocess.CompletedProcess(
            [], 0, stdout=json.dumps({"runtimes": [runtime("26.0", [("iPad", "tablet")])]})
        )
        with self.assertRaisesRegex(RuntimeError, "No available iOS simulator runtime"):
            create_simulator()
        run.assert_called_once()

    @patch("coverage_analytics.ios.subprocess.run")
    def test_create_failure_is_not_silenced(self, run):
        run.side_effect = [
            subprocess.CompletedProcess([], 0, stdout=json.dumps({
                "runtimes": [runtime("26.0", [("iPhone", "phone")])]
            })),
            subprocess.CalledProcessError(1, ["xcrun", "simctl", "create"]),
        ]
        with self.assertRaises(subprocess.CalledProcessError):
            create_simulator()


if __name__ == "__main__":
    unittest.main()
