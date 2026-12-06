# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

"""Find and create iOS simulators."""

import json
import logging
import subprocess


logger = logging.getLogger(__name__)


async def get_ios_device(ctx, device_name, is_sim=False, exact_match_only=False):
    stdout = await ctx.execute(["xcrun", "xcdevice", "list"])
    devices = json.loads(stdout)

    candidates = {}
    for device in devices:
        if (
            device_name in device["name"]
            and device["available"]
            and is_sim == device["simulator"]
        ):
            if device_name == device["name"]:
                return device["identifier"]
            if not exact_match_only:
                candidates[device["name"]] = device["identifier"]

    if candidates and not exact_match_only:
        name, identifier = next(iter(candidates.items()))
        logger.warning(
            "Exact match not found for device name. Using device %s (%s).",
            name,
            identifier,
        )
        return identifier

    message = (" matching '%s'" % device_name) if device_name else ""
    raise RuntimeError("No available iOS simulators found%s" % message)


def create_simulator() -> str:
    result = subprocess.run(
        ["xcrun", "simctl", "list", "runtimes", "--json"],
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    runtimes = json.loads(result.stdout)["runtimes"]
    candidates = []
    for runtime in runtimes:
        if not runtime["isAvailable"] or not runtime["identifier"].startswith(
            "com.apple.CoreSimulator.SimRuntime.iOS-"
        ):
            continue
        iphones = [
            device for device in runtime.get("supportedDeviceTypes", [])
            if device["productFamily"] == "iPhone"
        ]
        if iphones:
            version = tuple(int(part) for part in runtime["version"].split("."))
            candidates.append((version, runtime["identifier"], iphones[0]["identifier"]))
    if not candidates:
        raise RuntimeError("No available iOS simulator runtime supports an iPhone")

    _, runtime, device_type = sorted(candidates, key=lambda candidate: candidate[0])[-1]
    result = subprocess.run(
        ["xcrun", "simctl", "create", "Coverage CI iPhone", device_type, runtime],
        stdout=subprocess.PIPE,
        text=True,
        check=True,
    )
    device = result.stdout.strip()
    if not device:
        raise RuntimeError("simctl did not return a simulator identifier")
    return device


if __name__ == "__main__":
    print(create_simulator())
