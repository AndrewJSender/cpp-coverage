# Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
# Licensed under the MIT License. See LICENSE for details.

import logging
import re
import xml.etree.ElementTree as XmlET

from coverage_analytics.line_coverage import write_line_coverage

logger = logging.getLogger(__name__)


async def split_xml_data_to_json(xml_root, output_path, build_info):
    files = []
    for file in xml_root.findall(".//class"):
        line_hits = {
            int(line.get("number")): int(line.get("hits"))
            for line in file.find(".//lines")
        }
        files.append((file.get("filename"), line_hits))
    write_line_coverage(files, output_path, build_info)


async def adjust_xml_file(file_path):
    logger.debug("Adjusting xml file: %s", file_path)
    with open(file_path, "r") as f:
        txt = f.read()
    # remove whitespacing
    txt = txt.replace("\n", "")
    txt = re.sub(r">\s+<", "><", txt)
    root = XmlET.fromstring(txt)
    tree = XmlET.ElementTree(root)
    tree.write(file_path)

    return root
