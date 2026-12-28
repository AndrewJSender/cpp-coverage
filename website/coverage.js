// Copyright (c) 2026 Andrew J. Sender (AndrewJ.Sender@gmail.com)
// Licensed under the MIT License. See LICENSE for details.

const STATS_TYPE_ORDER = ["functions", "lines", "regions", "branches"];
let function_report_state = { pending: 0, loaded: 0, errors: 0, functions: 0 };
const source_report_state = { lines: null, reports: new Map(), pending: new Set(), errors: new Set() };
let source_selection = null;
let function_scope = null;

function is_path_in_scope(path, file_path) {
    let directory = path.endsWith("/") ? path.slice(0, -1) : path;
    return path === "." || file_path === path || file_path.startsWith(`${directory}/`);
}

function function_declarator(name) {
    let template_depth = 0;
    let declarator_end = name.length;
    for (let index = 0; index < name.length; index++) {
        let character = name[index];
        if (character === "<") {
            template_depth += 1;
        } else if (character === ">") {
            template_depth = Math.max(template_depth - 1, 0);
        } else if (character === "(" && template_depth === 0) {
            declarator_end = index;
            break;
        }
    }

    let declarator = name.slice(0, declarator_end);
    template_depth = 0;
    let candidate = null;
    for (let index = 0; index < declarator.length; index++) {
        let character = declarator[index];
        if (character === "<") {
            template_depth += 1;
        } else if (character === ">") {
            template_depth = Math.max(template_depth - 1, 0);
        } else if (/\s/.test(character) && template_depth === 0) {
            let prefix = declarator.slice(0, index).trimEnd();
            if (!prefix.endsWith("operator")) {
                candidate = declarator.slice(index + 1).trimStart();
            }
        }
    }
    return candidate === null ? name : candidate + name.slice(declarator_end);
}

function split_function_scope(name) {
    // Split a demangled name on "::" outside template/argument nesting, e.g.
    // "CoverageClass::functionCovered()" -> ["CoverageClass", "functionCovered()"].
    name = function_declarator(name);
    let parts = [];
    let depth = 0;
    let start = 0;
    let index = 0;
    while (index < name.length - 1) {
        let character = name[index];
        if ("<([{".includes(character)) {
            depth += 1;
        } else if (">)]}".includes(character)) {
            depth = Math.max(depth - 1, 0);
        } else if (depth === 0 && name.startsWith("::", index)) {
            parts.push(name.slice(start, index));
            index += 2;
            start = index;
            continue;
        }
        index += 1;
    }
    parts.push(name.slice(start));
    let components = parts.filter(part => part !== "");
    return components.length ? components : [name];
}

function function_scope_url(name) {
    let url = new URL(window.location.href);
    url.search = "";
    url.hash = "";
    url.searchParams.set("view", "function");
    if (name !== null) {
        url.searchParams.set("function", name);
    }
    return url.toString();
}

function is_function_in_scope(scope, function_name) {
    let qualified_name = function_declarator(function_name);
    return scope === null || qualified_name === scope || qualified_name.startsWith(`${scope}::`);
}

function resolve_function_scope(parts, functions_data) {
    let node = functions_data["."] ?? {};
    for (let index = 0; index < parts.length; index++) {
        let part = parts[index];
        if (part in (node["scopes"] ?? {})) {
            node = node["scopes"][part];
        } else if (index === parts.length - 1 && part in (node["functions"] ?? {})) {
            return { type: "function", name: node["functions"][part] };
        } else {
            return null;
        }
    }
    return { type: "scope", node };
}

function append_scope_note(nav, text) {
    let note = document.createElement("p");
    note.className = "scope-note";
    note.textContent = text;
    nav.appendChild(note);
}

function render_function_scope_nav(functions_data) {
    let nav = document.getElementById("function_scope_nav");
    nav.hidden = false;
    nav.replaceChildren();
    if (!functions_data) {
        append_scope_note(nav, "The function index (data/functions.json) could not be loaded.");
        return;
    }

    let parts = function_scope === null ? [] : split_function_scope(function_scope);
    let breadcrumb = document.createElement("p");
    breadcrumb.className = "scope-breadcrumb";
    let root_link = document.createElement("a");
    root_link.href = function_scope_url(null);
    root_link.textContent = "All functions";
    breadcrumb.appendChild(root_link);
    parts.forEach((part, index) => {
        breadcrumb.appendChild(document.createTextNode(" :: "));
        if (index === parts.length - 1) {
            let current = document.createElement("strong");
            current.textContent = part;
            breadcrumb.appendChild(current);
        } else {
            let anchor = document.createElement("a");
            anchor.href = function_scope_url(parts.slice(0, index + 1).join("::"));
            anchor.textContent = part;
            breadcrumb.appendChild(anchor);
        }
    });
    nav.appendChild(breadcrumb);

    let resolved = resolve_function_scope(parts, functions_data);
    if (resolved === null) {
        append_scope_note(nav, `"${function_scope}" was not found in the function index.`);
        return;
    }
    if (resolved.type === "function") {
        append_scope_note(nav, "Each row below shows this function in one coverage report.");
        return;
    }

    let children = document.createElement("ul");
    children.className = "scope-children";
    let append_child_link = (label, target) => {
        let item = document.createElement("li");
        let anchor = document.createElement("a");
        anchor.href = function_scope_url(target);
        anchor.textContent = label;
        item.appendChild(anchor);
        children.appendChild(item);
    };
    for (let scope_name of Object.keys(resolved.node["scopes"] ?? {})) {
        append_child_link(`${scope_name}::`, [...parts, scope_name].join("::"));
    }
    for (let function_name of Object.values(resolved.node["functions"] ?? {})) {
        append_child_link(split_function_scope(function_name).at(-1), function_name);
    }
    nav.appendChild(children);
}

function append_platform_stats_row(stats_table, platform, file_platform_stats_covered, file_stats_count) {
    let stats_table_body = stats_table.getElementsByTagName("tbody")[0]
    let platform_row = stats_table_body.insertRow();
    let platform_name = platform_row.insertCell();
    platform_row.className = `${platform} row`;
    platform_name.innerHTML = platform;
    let platform_covered = platform_row.insertCell();
    platform_covered.innerHTML = file_platform_stats_covered;
    platform_covered.className = "covered";
    let platform_count = platform_row.insertCell();
    platform_count.innerHTML = file_stats_count;
    platform_count.className = "count";
    let platform_covered_percent = platform_row.insertCell();
    platform_covered_percent.textContent = file_stats_count
        ? `${Math.round(file_platform_stats_covered / file_stats_count * 100)}%` : "—";
    platform_covered_percent.className = "covered_percent";
}

function update_platform_stats_row(total_row, file_platform_stats_covered, file_stats_count) {
    let total_covered_cell = total_row.getElementsByClassName("covered")[0];
    let prev_total_covered = parseInt(total_covered_cell.innerHTML);
    let new_covered = prev_total_covered + file_platform_stats_covered;
    total_covered_cell.innerHTML = new_covered;

    let total_count_cell = total_row.getElementsByClassName("count")[0];
    let prev_total_count = parseInt(total_count_cell.innerHTML);
    let new_count = prev_total_count + file_stats_count;
    total_count_cell.innerHTML = new_count;

    let total_covered_percent_cell = total_row.getElementsByClassName("covered_percent")[0];
    total_covered_percent_cell.textContent = new_count
        ? `${Math.round(new_covered / new_count * 100)}%` : "—";
}

function update_summary_file_stats_table(file_row, stats_type, platform, file_summary) {
    let stats_table = file_row.getElementsByClassName(`${stats_type} table`)[0];
    let file_platform_stats_covered = file_summary[stats_type]["covered"];
    let file_stats_count = file_summary[stats_type]["count"];

    // total row
    let total_row = stats_table.getElementsByClassName("total row")[0];
    if (total_row == undefined) {
        append_platform_stats_row(stats_table, "total", file_platform_stats_covered, file_stats_count);
    } else {
        update_platform_stats_row(total_row, file_platform_stats_covered, file_stats_count)
    }

    // platform row
    let platform_row = stats_table.getElementsByClassName(`${platform} row`)[0];
    if (platform_row == undefined) {
        append_platform_stats_row(stats_table, platform, file_platform_stats_covered, file_stats_count);
    } else {
        update_platform_stats_row(platform_row, file_platform_stats_covered, file_stats_count)
    }
}

function update_summary_table(path, platform, summary_data) {
    let summary_total_row = document.getElementById("Total");
    let card_totals = Object.fromEntries(STATS_TYPE_ORDER.map(stats_type => [stats_type, { covered: 0, count: 0 }]));
    for (let file of summary_data["data"][0]["files"]) {
        let file_name = `./${file["filename"]}`;
        if (!is_path_in_scope(path, file_name)) {
            continue
        }

        let file_summary = file["summary"];
        for (let stats_type of STATS_TYPE_ORDER) {
            if (stats_type in file_summary) {
                card_totals[stats_type].covered += file_summary[stats_type]["covered"];
                card_totals[stats_type].count += file_summary[stats_type]["count"];
            }
        }

        let path_parts = path.split("/");
        let file_path_parts = file_name.split("/").slice(0, path_parts.length + 1);
        let file_path = file_path_parts.join("/");
        let file_row = document.getElementById(file_path);
        if (file_row) {
            for (let stats_type of STATS_TYPE_ORDER) {
                if (stats_type in file_summary) {
                    update_summary_file_stats_table(summary_total_row, stats_type, platform, file_summary)
                    update_summary_file_stats_table(file_row, stats_type, platform, file_summary)
                }
            }
        }

    }
    update_coverage_cards(card_totals);
}

function update_coverage_cards(card_totals) {
    for (let [stats_type, totals] of Object.entries(card_totals)) {
        let card = document.querySelector(`.coverage-card[data-stat="${stats_type}"]`);
        if (!card) {
            continue;
        }

        let covered_cell = card.dataset.covered || 0;
        let count_cell = card.dataset.count || 0;
        let covered = Number(covered_cell) + totals.covered;
        let count = Number(count_cell) + totals.count;
        card.dataset.covered = covered;
        card.dataset.count = count;

        let value = card.querySelector(".card-value");
        let detail = card.querySelector(".card-detail");
        let progress = card.querySelector(".progress-value");
        if (count === 0) {
            value.textContent = "—";
            detail.textContent = "No coverage points";
            progress.style.width = "0%";
            card.removeAttribute("data-level");
            continue;
        }

        let percent = Math.round(covered / count * 100);
        value.textContent = `${percent}%`;
        detail.textContent = `${covered} of ${count} covered`;
        progress.style.width = `${percent}%`;
        card.dataset.level = percent < 60 ? "low" : "good";
    }
}

function update_file_details(path, platform, file_details) {
    if (!Array.isArray(file_details?.segments)) {
        throw new Error(`Missing coverage segments for ${path} (${platform})`);
    }
    source_report_state.reports.set(platform, file_details);
    source_report_state.pending.delete(platform);
    source_report_state.errors.delete(platform);

    let selector = document.getElementById("source_report");
    if (![...selector.options].some(option => option.value === platform)) {
        selector.add(new Option(platform, platform));
        selector.disabled = false;
    }
    render_source_coverage();
}

function source_column_offset(text, column) {
    let bytes = 1;
    let offset = 0;
    for (let character of text) {
        if (bytes >= column) {
            break;
        }
        bytes += new TextEncoder().encode(character).length;
        offset += character.length;
    }
    return offset;
}

function get_source_selection(url_params) {
    let parameter_names = ["lnStart", "colStart", "lnEnd", "colEnd"];
    if (!parameter_names.every(name => url_params.has(name))) {
        return null;
    }

    let [ln_start, col_start, ln_end, col_end] = parameter_names.map(name => Number(url_params.get(name)));
    if (![ln_start, col_start, ln_end, col_end].every(value => Number.isSafeInteger(value) && value > 0)) {
        return null;
    }
    if (ln_start > ln_end || (ln_start === ln_end && col_start > col_end)) {
        return null;
    }
    return { ln_start, col_start, ln_end, col_end };
}

function source_selection_range(text, line) {
    if (!source_selection || line < source_selection.ln_start || line > source_selection.ln_end) {
        return null;
    }

    let start = line === source_selection.ln_start && source_selection.col_start !== null
        ? source_column_offset(text, source_selection.col_start)
        : 0;
    let end = line === source_selection.ln_end && source_selection.col_end !== null
        ? source_column_offset(text, source_selection.col_end)
        : text.length;
    return start < end ? { start, end } : null;
}

function source_position(cell, node, offset) {
    let row = cell.parentElement;
    let line_match = row.id.match(/^L(\d+)$/);
    if (!line_match) {
        return null;
    }

    let prefix = document.createRange();
    prefix.setStart(cell, 0);
    prefix.setEnd(node, offset);
    let character_offset = prefix.toString().length;
    let text = source_report_state.lines[Number(line_match[1]) - 1];
    return {
        line: Number(line_match[1]),
        column: new TextEncoder().encode(text.slice(0, character_offset)).length + 1
    };
}

function update_source_selection_url() {
    let selection = window.getSelection();
    if (!selection || selection.isCollapsed || !selection.rangeCount) {
        return;
    }

    let range = selection.getRangeAt(0);
    let start_element = range.startContainer.nodeType === Node.ELEMENT_NODE
        ? range.startContainer
        : range.startContainer.parentElement;
    let end_element = range.endContainer.nodeType === Node.ELEMENT_NODE
        ? range.endContainer
        : range.endContainer.parentElement;
    let start_cell = start_element?.closest("#file_details_table td:nth-child(3)");
    let end_cell = end_element?.closest("#file_details_table td:nth-child(3)");
    if (!start_cell || !end_cell || !source_report_state.lines) {
        return;
    }

    let start = source_position(start_cell, range.startContainer, range.startOffset);
    let end = source_position(end_cell, range.endContainer, range.endOffset);
    if (start && end && (start.line < end.line || (start.line === end.line && start.column < end.column))) {
        update_source_selection_url_for_range(start, end);
    }
}

function update_source_selection_url_for_range(start, end) {
    let url = new URL(window.location.href);
    url.searchParams.set("lnStart", start.line);
    url.searchParams.set("colStart", start.column);
    url.searchParams.set("lnEnd", end.line);
    url.searchParams.set("colEnd", end.column);
    url.hash = "";
    window.history.replaceState(null, "", url);
    source_selection = {
        ln_start: start.line,
        col_start: start.column,
        ln_end: end.line,
        col_end: end.column
    };
}

function build_line_coverage(lines, segments, executed_mapping = false) {
    let coverage = lines.map(() => ({ count: null, ranges: [] }));
    // Cobertura-derived reports use column zero for independent line hits.
    if (segments.every(segment => segment[1] === 0)) {
        for (let [line, , count, has_count] of segments) {
            if (coverage[line - 1] && has_count) {
                coverage[line - 1].count = count;
                coverage[line - 1].ranges = [{ start: 0, end: lines[line - 1].length, count }];
            }
        }
        return coverage;
    }

    let index = 0;
    let wrapped = null;
    for (let line = 1; line <= lines.length; line++) {
        let line_segments = [];
        while (index < segments.length && segments[index][0] === line) {
            line_segments.push(segments[index++]);
        }
        let entries = line_segments.filter(segment => segment[3] && segment[4] && !segment[5]);
        let first = line_segments[0];
        let skipped = first && !first[3] && first[4];
        let mapped = (!skipped && (wrapped?.[3] || entries.length > 0))
            || line_segments.some(segment => segment[3] && segment[4]);
        let stats = coverage[line - 1];
        if (mapped) {
            // LLVM uses the maximum region-entry/wrapped count, not their sum.
            stats.count = Math.max(wrapped?.[2] ?? 0, ...entries.map(segment => segment[2]));
        }

        let active = wrapped;
        let start = 0;
        for (let segment of line_segments) {
            let end = source_column_offset(lines[line - 1], segment[1]);
            if (active?.[3] && !active[5] && start < end) {
                stats.ranges.push({ start, end, count: active[2] });
            }
            active = segment;
            start = end;
        }
        if (active?.[3] && !active[5] && start < lines[line - 1].length) {
            stats.ranges.push({ start, end: lines[line - 1].length, count: active[2] });
        }
        // llvm-cov leaves lines unmapped when a skipped preprocessor region
        // wraps them; executed mapping counts their instrumented ranges instead.
        if (executed_mapping && stats.count === null && stats.ranges.length) {
            stats.count = Math.max(...stats.ranges.map(range => range.count));
        }
        if (line_segments.length) {
            wrapped = line_segments[line_segments.length - 1];
        }
    }
    return coverage;
}

function render_source_coverage() {
    if (!source_report_state.lines) {
        return;
    }
    let selected = document.getElementById("source_report").value;
    let executed_mapping = document.getElementById("line_mapping").value === "executed";
    let reports = [...source_report_state.reports.entries()]
        .filter(([platform]) => selected === "" || platform === selected)
        .map(([, details]) => build_line_coverage(source_report_state.lines, details.segments, executed_mapping));
    let body = document.getElementById("file_details_table_body");
    body.replaceChildren();
    let selection_target = null;
    source_report_state.lines.forEach((text, index) => {
        let row = body.insertRow();
        row.id = `L${index + 1}`;
        let anchor = document.createElement("a");
        anchor.href = `#${row.id}`;
        anchor.textContent = index + 1;
        row.insertCell().appendChild(anchor);

        let stats = reports.map(report => report[index]);
        let counts = stats.map(line => line.count).filter(count => count !== null);
        let count = counts.length ? counts.reduce((sum, value) => sum + value, 0) : null;
        let count_cell = row.insertCell();
        count_cell.className = count === null ? "skipped-line" : count > 0 ? "covered-line" : "uncovered-line";
        count_cell.textContent = count ?? "";
        count_cell.title = count === null ? "Not instrumented" : `${count} executions`;

        let source_cell = row.insertCell();
        let ranges = stats.flatMap(line => line.ranges);
        let selection_range = source_selection_range(text, index + 1);
        let boundaries = [...new Set([
            0,
            text.length,
            ...ranges.flatMap(range => [range.start, range.end]),
            ...(selection_range ? [selection_range.start, selection_range.end] : [])
        ])]
            .sort((a, b) => a - b);
        for (let boundary = 0; boundary < boundaries.length - 1; boundary++) {
            let start = boundaries[boundary];
            let end = boundaries[boundary + 1];
            let covering = ranges.filter(range => range.start <= start && range.end >= end);
            let part = text.slice(start, end);
            let uncovered = covering.length && covering.every(range => range.count === 0);
            let highlighted = selection_range && selection_range.start <= start && selection_range.end >= end;
            if (uncovered || highlighted) {
                let span = document.createElement("span");
                span.className = [
                    uncovered ? "uncovered-region" : "",
                    highlighted ? "source-selection" : ""
                ].filter(Boolean).join(" ");
                if (uncovered) {
                    span.title = "Uncovered region: 0 executions";
                }
                span.textContent = part;
                source_cell.appendChild(span);
                if (highlighted && selection_target === null) {
                    selection_target = span;
                }
            } else {
                source_cell.appendChild(document.createTextNode(part));
            }
        }
    });
    document.getElementById("source_count_header").textContent = selected === "" && reports.length > 1
        ? "Count (sum)" : "Count";
    let status;
    if (selected !== "" && reports.length === 0) {
        status = source_report_state.pending.has(selected)
            ? `Coverage details for ${selected} are loading.`
            : `Coverage details for ${selected} are unavailable.`;
    } else if (reports.length === 0) {
        status = source_report_state.pending.size
            ? "Source text loaded; coverage details are loading."
            : "Source text loaded; coverage details are unavailable.";
    } else if (source_report_state.pending.size) {
        status = `${reports.length} loaded report(s); ${source_report_state.pending.size} report(s) still loading.`;
    } else if (source_report_state.errors.size) {
        status = `${reports.length} loaded report(s); coverage details unavailable for ${source_report_state.errors.size} report(s).`;
    } else {
        status = selected === "" && reports.length > 1
            ? `${reports.length} loaded reports summed. Select a report to compare with its LLVM HTML.`
            : "Line counts and uncovered regions for the selected report. Blank counts are not instrumented.";
        if (executed_mapping) {
            status += " Executed-region mapping also counts executed lines inside preprocessor conditionals.";
        }
    }
    document.getElementById("source_status").textContent = status;
    if (source_selection) {
        (selection_target ?? document.getElementById(`L${source_selection.ln_start}`))
            ?.scrollIntoView({ block: "nearest", inline: "nearest" });
    } else if (window.location.hash) {
        document.getElementById(window.location.hash.slice(1))?.scrollIntoView({ block: "nearest" });
    }
}

async function load_source_coverage(path, platform, coverage_path, summary_data) {
    let has_file = summary_data.data.some(export_data =>
        export_data.files.some(file => `./${file.filename}` === path));
    if (!has_file) {
        source_report_state.pending.delete(platform);
        render_source_coverage();
        return;
    }

    try {
        let response = await fetch(`${coverage_path}/code_coverage_details/${path}.json`, { cache: "no-store" });
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        update_file_details(path, platform, await response.json());
    } catch (error) {
        console.error(`Unable to load source coverage for ${platform}:`, error);
        source_report_state.pending.delete(platform);
        source_report_state.errors.add(platform);
        let message = document.getElementById("source_error");
        message.hidden = false;
        message.textContent += ` Source coverage unavailable for ${platform}: ${error.message}.`;
        render_source_coverage();
    }
}


function handle_files_data (path, manifest_data, files_data) {
    source_report_state.pending = new Set(Object.keys(manifest_data));
    source_report_state.errors.clear();
    init_summary_table(path, manifest_data, files_data);
    init_function_table(Object.keys(manifest_data).length);
    
    let coverage_ul = document.getElementById("coverage_list");
    Object.entries(manifest_data).forEach(([platform, value]) => {
        console.debug(platform, value);
        let coverage_path = value["path"];
        let coverage_file = value["coverage_file"];
        let list_item = document.createElement("li");
        let anchor = document.createElement("a");
        anchor.href = coverage_path;
        anchor.innerHTML = platform;
        list_item.appendChild(anchor);
        coverage_ul.appendChild(list_item);

        fetch(`${coverage_path}/coverage_details.json`, { cache: "no-store" })
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }
                return response.json();
            })
            .then(details_data => {
                add_function_rows(path, platform, details_data);
                complete_function_report();
            })
            .catch(error => {
                console.error(`Unable to load function details for ${platform}:`, error);
                function_report_state.errors += 1;
                complete_function_report();
            });

        fetch(`${coverage_path}/${coverage_file}`, { cache: "no-store" }).then(response => {
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            return response.json();
        }).then(summary_data => {
            console.debug("Summary: ", summary_data);
            update_summary_table(path, platform, summary_data);
            if (document.getElementById("file_details_div").hidden) {
                console.debug("File details hidden");
            } else {
                return load_source_coverage(path, platform, coverage_path, summary_data);
            }
        }).catch(error => {
            console.error(`Unable to load coverage summary for ${platform}:`, error);
            source_report_state.pending.delete(platform);
            source_report_state.errors.add(platform);
            render_source_coverage();
        });
    });
}

function init_function_table(report_count) {
    document.getElementById("function_table_body").replaceChildren();
    function_report_state = { pending: report_count, loaded: 0, errors: 0, functions: 0 };
    document.getElementById("function_report_status").textContent = report_count
        ? "Loading function details…"
        : "No coverage reports were found.";
}

function add_function_rows(path, platform, details_data) {
    let function_table_body = document.getElementById("function_table_body");
    let functions = Array.isArray(details_data["data"])
        ? details_data["data"].flatMap(export_data => export_data["functions"] || [])
        : details_data["functions"];
    if (!Array.isArray(functions)) {
        return;
    }

    for (let covered_function of functions) {
        let filenames = Array.isArray(covered_function["filenames"])
            ? covered_function["filenames"]
            : [];
        let expanded_file_ids = new Set(covered_function["expandedFiles"] || []);
        let filename = filenames.find((_, file_id) => !expanded_file_ids.has(file_id));
        if (!filename) {
            continue;
        }
        let file_path = `./${filename.replace(/^\.?\//, "")}`;
        if (!is_path_in_scope(path, file_path)) {
            continue;
        }

        let is_covered = Number(covered_function["count"]) > 0;
        let display_name = covered_function["demangled_name"] || covered_function["name"] || "(unnamed function)";
        let row = function_table_body.insertRow();
        row.dataset.coverage = is_covered ? "covered" : "uncovered";
        row.dataset.fullName = display_name;

        let status_cell = row.insertCell();
        let status_badge = document.createElement("span");
        status_badge.className = `function-badge${is_covered ? "" : " uncovered"}`;
        status_badge.textContent = is_covered ? "Covered" : "Not covered";
        status_cell.appendChild(status_badge);

        let function_name_cell = row.insertCell();
        let function_anchor = document.createElement("a");
        function_anchor.href = function_scope_url(display_name);
        function_anchor.textContent = display_name;
        function_name_cell.appendChild(function_anchor);
        function_name_cell.title = covered_function["name"] || "";
        row.insertCell().textContent = filename;
        let calls_cell = row.insertCell();
        if (covered_function["count_kind"] === "execution_indicator") {
            calls_cell.textContent = "—";
            calls_cell.title = "Call counts are not available in this report.";
        } else {
            calls_cell.textContent = covered_function["count"] ?? 0;
        }
        row.insertCell().textContent = platform;
        function_report_state.functions += 1;
    }
    apply_function_filters();
}

function complete_function_report() {
    function_report_state.pending -= 1;
    function_report_state.loaded += 1;
    if (function_report_state.pending > 0) {
        return;
    }

    let status = document.getElementById("function_report_status");
    if (function_report_state.functions === 0) {
        status.textContent = function_report_state.errors
            ? `Function details could not be loaded for ${function_report_state.errors} report(s), or are not available for this coverage format.`
            : "No function-level coverage data is available for this report.";
        return;
    }

    apply_function_filters();
}

function update_function_report_status(visible_count) {
    if (function_report_state.pending > 0 || function_report_state.functions === 0) {
        return;
    }
    let plural = count => `function entr${count === 1 ? "y" : "ies"}`;
    let status_text = visible_count === function_report_state.functions
        ? `${function_report_state.functions} ${plural(function_report_state.functions)} shown`
        : `${visible_count} of ${function_report_state.functions} ${plural(function_report_state.functions)} shown`;
    if (function_report_state.errors) {
        status_text += ` · function details unavailable for ${function_report_state.errors} report(s)`;
    }
    document.getElementById("function_report_status").textContent = status_text;
}

function apply_function_filters() {
    let coverage_filter = document.getElementById("function_filter").value;
    let search_term = document.getElementById("function_search").value.toLowerCase();
    let visible_count = 0;
    for (let row of document.getElementById("function_table_body").rows) {
        if (row.id === "function_empty_row") {
            continue;
        }
        let matches_coverage = coverage_filter == "all" || row.dataset.coverage == coverage_filter;
        let matches_search = row.textContent.toLowerCase().includes(search_term);
        let matches_scope = is_function_in_scope(function_scope, row.dataset.fullName || "");
        row.hidden = !matches_coverage || !matches_search || !matches_scope;
        if (!row.hidden) {
            visible_count += 1;
        }
    }

    let empty_row = document.getElementById("function_empty_row");
    if (visible_count === 0 && function_report_state.functions > 0) {
        if (!empty_row) {
            empty_row = document.getElementById("function_table_body").insertRow();
            empty_row.id = "function_empty_row";
            let cell = empty_row.insertCell();
            cell.colSpan = 5;
            cell.className = "function-empty";
        }
        empty_row.cells[0].textContent = "No functions match these filters.";
        empty_row.hidden = false;
    } else if (empty_row) {
        empty_row.hidden = true;
    }
    update_function_report_status(visible_count);
}


function handle_manifest(path, manifest_data) {
    let files_promise = fetch("data/files.json").then(response => response.json());
    let functions_promise = fetch("data/functions.json")
        .then(response => response.ok ? response.json() : null)
        .catch(error => {
            console.error("Unable to load the function index:", error);
            return null;
        });
    Promise.all([files_promise, functions_promise]).then(([files_data, functions_data]) => {
        console.debug("files_data: ", files_data);
        console.debug("functions_data: ", functions_data);
        handle_files_data(path, manifest_data, files_data);
        render_function_scope_nav(functions_data);
    });
}

function list_path(path, files) {
    let parts = path.split("/");
    for (let part of parts) {
        if (part in files) {
            // double click into folder
            files = files[part];
        } else {
            // check if this is a file
            console.assert(part in files["files"], `Path ${path} not found in manifest`);
            // return the file
            let file = {};
            file[part] = files["files"][part];
            return file;
        }
    }

    let folders = {};
    for (let folder in files) {
        if (folder != "files") {
            folders[folder] = `${path}/${folder}`;
        }
    }
    return Object.assign({}, folders, files["files"]);
}

function init_summary_cell(file_row, stats_type) {
    let function_cell = file_row.insertCell();
    let function_table = document.createElement("table");
    function_table.className = `${stats_type} table`;
    function_table.createTHead().insertRow().innerHTML = "<th>Platform</th><th>Covered</th><th>Count</th><th>Covered %</th>";
    function_table.createTBody();
    function_cell.appendChild(function_table);
}

function init_summary_row(summary_table, file_path) {
    let file_row = summary_table.insertRow();
    file_row.id = file_path;
    let file_path_cell = file_row.insertCell();

    if (file_path == "Total") {
        file_path_cell.innerHTML = file_path;
    } else {
        let anchor = document.createElement("a");
        anchor.href = `?path=${file_path}`;
        anchor.innerHTML = file_path;
        file_path_cell.appendChild(anchor);
    }

    for (let stats_type of STATS_TYPE_ORDER) {
        init_summary_cell(file_row, stats_type);
    }
}

function init_summary_table(path, manifest, files_data) {
    console.log("Updating summary table for path: ", path);
    let summary_table = document.getElementById("summary_table_body");
    let file_details_div = document.getElementById("file_details_div");
    init_summary_row(summary_table, "Total")
    let files = list_path(path, files_data);
    for (const [file_name, file_path] of Object.entries(files)) {
        init_summary_row(summary_table, file_path)
        if (path == file_path) {
            file_details_div.hidden = false;
            init_file_details_table_body(path, files_data.source_root ?? "../../../../")
        } else {
            file_details_div.hidden = true;
        }
    }
}

function init_parent_anchor(path) {
    let parent_anchor = document.getElementById("parent_anchor");
    if (function_scope !== null) {
        let parent_scope = split_function_scope(function_scope).slice(0, -1).join("::");
        parent_anchor.href = function_scope_url(parent_scope || null);
        parent_anchor.textContent = parent_scope
            ? `Go to parent scope .. (${parent_scope})`
            : "Go to all functions";
        return;
    }
    let parent_path = path.split("/").slice(0, -1).join("/");
    if (parent_path) {
        parent_anchor.href = `?path=${parent_path}`;
        parent_anchor.textContent = `Go to parent .. (${parent_path})`;
    } else {
        parent_anchor.hidden = true;
    }
}

function init_file_details_table_body(path, source_root) {
    let file_details_table = document.getElementById("file_details_table");
    file_details_table.hidden = false;
    const source_url = new URL(path, new URL(source_root, window.location.href));
    fetch(source_url).then(response => {
        if (!response.ok) {
            throw new Error(`HTTP ${response.status} loading ${source_url}`);
        }
        return response.text();
    }).then(file => {
        let lines = file.split(/\r\n|\n/);
        if (lines[lines.length - 1] === "") {
            lines.pop();
        }
        source_report_state.lines = lines;
        render_source_coverage();
    }).catch(error => {
        console.error("Unable to load source text:", error);
        document.getElementById("source_status").textContent = "Source text could not be loaded.";
        let message = document.getElementById("source_error");
        message.hidden = false;
        message.textContent += ` Source text unavailable: ${error.message}.`;
    });
}

function select_view_tab(view) {
    let views = {
        path: { tab: "path_tab", panels: ["path_panel", "file_details_div"] },
        function: { tab: "function_tab", panels: ["function_panel"] },
    };
    for (let [name, elements] of Object.entries(views)) {
        let selected = name === view;
        let tab = document.getElementById(elements.tab);
        tab.setAttribute("aria-selected", selected);
        tab.tabIndex = selected ? 0 : -1;
        for (let panel of elements.panels) {
            document.getElementById(panel).classList.toggle("view-hidden", !selected);
        }
    }
}

function on_load() {
    console.log("Initializing...");

    const urlParams = new URLSearchParams(window.location.search);
    const path = urlParams.has("path") ? urlParams.get("path") : ".";
    function_scope = urlParams.get("function");
    source_selection = get_source_selection(urlParams);
    init_parent_anchor(path);
    document.getElementById("function_filter").addEventListener("change", apply_function_filters);
    document.getElementById("function_search").addEventListener("input", apply_function_filters);
    document.getElementById("source_report").addEventListener("change", render_source_coverage);
    const line_mapping = document.getElementById("line_mapping");
    if (urlParams.get("lineMapping") === "executed") {
        line_mapping.value = "executed";
    }
    line_mapping.addEventListener("change", () => {
        let url = new URL(window.location.href);
        if (line_mapping.value === "executed") {
            url.searchParams.set("lineMapping", "executed");
        } else {
            url.searchParams.delete("lineMapping");
        }
        window.history.replaceState(null, "", url);
        render_source_coverage();
    });
    document.addEventListener("selectionchange", update_source_selection_url);
    const view_tabs = ["path_tab", "function_tab"].map(id => document.getElementById(id));
    view_tabs.forEach((tab, index) => {
        tab.addEventListener("click", () => select_view_tab(index === 0 ? "path" : "function"));
        tab.addEventListener("keydown", event => {
            let next_index;
            if (event.key === "ArrowRight") {
                next_index = (index + 1) % view_tabs.length;
            } else if (event.key === "ArrowLeft") {
                next_index = (index + view_tabs.length - 1) % view_tabs.length;
            } else if (event.key === "Home") {
                next_index = 0;
            } else if (event.key === "End") {
                next_index = view_tabs.length - 1;
            } else {
                return;
            }
            event.preventDefault();
            view_tabs[next_index].focus();
            view_tabs[next_index].click();
        });
    });
    const requested_view = urlParams.get("view");
    select_view_tab(
        requested_view === "function" || (requested_view !== "path" && function_scope !== null)
            ? "function"
            : "path"
    );

    fetch("data/manifest.json").then(response => response.json()).then(manifest_data => {
        console.debug("Manifest: ", manifest_data);
        handle_manifest(path, manifest_data);
    });
    console.log("Initialization Complete.");
}
