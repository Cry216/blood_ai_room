#!/bin/sh
# Blood AI Room live demo — run while ai_room owns the room database for a local Git repository.
set -eu
printf '%s\n' 'Blood AI Room demo (simulated agents and usage)'

fast=0
if [ "${1-}" = --fast ]; then fast=1; shift; fi
bin=${1:-${AI_ROOM_BIN:-./ai_room}}
url=${2:-${AI_ROOM_URL:-http://127.0.0.1:8300/mcp}}
if [ "${3-}" = --fast ]; then fast=1; elif [ "$#" -gt 2 ]; then echo 'Usage: live_demo.sh [binary] [url] [--fast]' >&2; exit 2; fi
resolved=$(command -v "$bin" 2>/dev/null || true)
if [ -z "$resolved" ] || [ ! -x "$resolved" ]; then
    echo "Cannot run $bin; build ai_room first or pass its executable path (AI_ROOM_BIN)." >&2
    exit 2
fi
call() { printf '%s\n' "$2" | "$bin" --call "$url" "$1" -; }
step() {
    label=$1; tool=$2; payload=$3
    if ! result=$(call "$tool" "$payload"); then
        echo "Demo stopped at $label ($tool). Check the room URL, token, and server output." >&2
        exit 1
    fi
    printf '%s\n' "$label"
    if [ "$fast" -eq 0 ]; then sleep 0.5; fi
}

# --call returns structuredContent directly. Keep JSON-encoded paths intact so
# spaces, quotes and UTF-8 names survive without a JSON encoder dependency.
if ! status=$(call room_status '{}'); then
    echo 'Cannot inspect this room; check the server URL and token.' >&2
    exit 1
fi
# Read only top-level configuration and active_leases[].path. A literal
# "path" in a past citation is not an active lease. The native CLI emits
# compact JSON; skip entire quoted tokens (including escaped quotes).
if ! flags=$(printf '%s\n' "$status" | LC_ALL=C awk '
    {
        for (i=1; i<=length($0); i++) {
            c=substr($0,i,1)
            if (c ~ /[[:space:]]/ || c==":") continue
            if (c=="\"") {
                start=i
                while (++i<=length($0)) {
                    ch=substr($0,i,1)
                    if (ch=="\\") i++
                    else if (ch=="\"") break
                }
                token=substr($0,start,i-start+1)
                if (d==1 && token=="\"test_cmd_enabled\"") key="gate"
                else if (d==1 && token=="\"active_leases\"") key="leases"
                else if (leases && d==3 && key=="path") { print "lease:" token; key="" }
                else if (leases && d==3 && token=="\"path\"") key="path"
                else key=""
            } else if (c=="[" || c=="{") {
                if (key=="leases" && d==1 && c=="[") { leases=1; found=1 }
                key=""; d++
            } else if (c=="]" || c=="}") {
                if (leases && d==2) leases=0
                key=""; d--
            } else {
                if (key=="gate" && d==1) {
                    t=substr($0,i,5)
                    if (substr(t,1,4)=="true") gate="on"
                    else if (t=="false") gate="off"
                }
                key=""
            }
        }
    }
    END { if (!found || gate=="") exit 1; print "gate:" gate }
'); then
    echo 'Cannot read test and lease settings from room_status; no demo data written.' >&2
    exit 1
fi
if printf '%s\n' "$flags" | grep -Fxq 'gate:on'; then
    echo 'This scripted demo cannot supply a test receipt for --test-cmd; no demo data written. Keep the gate enabled. From the release directory, use: sh examples/walkthrough_csv/run_walkthrough.sh <binary>' >&2
    exit 1
fi
if ! files=$(call evidence_list '{}'); then
    echo 'Cannot list HEAD files; start ai_room on a Git repository first.' >&2
    exit 1
fi
paths=$(printf '%s\n' "$files" | awk '
    match($0, /"files"[[:space:]]*:[[:space:]]*\[/) {
        rest = substr($0, RSTART + RLENGTH)
        for (i = 1; i <= length(rest); i++) {
            c = substr(rest, i, 1)
            if (c == "]") break
            if (c != "\"") continue
            token = "\""
            for (i++; i <= length(rest); i++) {
                c = substr(rest, i, 1)
                token = token c
                if (c == "\\") { token = token substr(rest, ++i, 1); continue }
                if (c == "\"") break
            }
            # The hub disallows backslashes in scope paths. Skip escaped names,
            # including embedded newlines, instead of corrupting a citation.
            if (token !~ /\\/ && token !~ /[:*?]/) print token
        }
    }
')
path_json=
read_result=
old_ifs=$IFS
IFS='
'
set -f
for candidate in $paths; do
    if printf '%s\n' "$flags" | grep -Fxq "lease:$candidate"; then
        continue
    fi
    if read_result=$(call evidence_read "{\"path\":$candidate,\"start_line\":1,\"end_line\":1}" 2>/dev/null); then
        if ! printf '%s\n' "$read_result" | grep -q '"total_lines":0'; then
            path_json=$candidate
            break
        fi
    fi
done
set +f
IFS=$old_ifs
if [ -z "$path_json" ]; then
    echo 'No unleased nonempty HEAD-tracked UTF-8 text file with a valid scope path; try again when a lease expires.' >&2
    exit 1
fi
# A plain first-line word produces a verbatim HEAD citation; otherwise omit
# citations (empty-quote citations are rejected).
quote=$(printf '%s\n' "$read_result" | awk '
    match($0, /"content":"   1 \| [A-Za-z0-9_]+/) {
        word = substr($0, RSTART + length("\"content\":\"   1 | "), RLENGTH - length("\"content\":\"   1 | "))
        print word
    }
')
if [ -n "$quote" ]; then
    cites_json="[{\"path\":$path_json,\"start_line\":1,\"end_line\":1,\"quote\":\"$quote\"}]"
else
    cites_json="[]"
fi
id="$(date +%s)-$$"
fix="demo-fix-$id"
blind="demo-blind-$id"
step 'Room connected' room_status '{}'
step 'Working tree diff inspected' evidence_working_diff '{}'
step 'Kickoff posted' room_post '{"author":"orchestrator","body":"@claude @cursor Demo kickoff: inspect HEAD evidence and review the handoff."}'
step 'Review card opened' solve_create "{\"card_id\":\"$fix\",\"goal\":\"Demonstrate verified HEAD evidence and independent review\",\"mode\":\"normal\",\"scope\":[$path_json]}"
step 'Claude acquired file lease' lease_acquire "{\"card_id\":\"$fix\",\"path\":$path_json,\"agent\":\"claude\",\"ttl_ms\":120000}"
step 'Verified revision submitted (simulated usage recorded; no model called)' solve_submit "{\"card_id\":\"$fix\",\"author\":\"claude\",\"summary\":\"Read the tracked source at HEAD and documented its first line for review; no repository files were changed.\",\"citations\":$cites_json,\"model\":\"demo-claude\",\"input_tokens\":1200,\"output_tokens\":350,\"cost_micro_usd\":4200}"
step 'Handoff posted' room_post "{\"author\":\"claude\",\"to_agent\":\"cursor\",\"kind\":\"handoff\",\"card_id\":\"$fix\",\"body\":\"@cursor Please independently review the HEAD-verified citation.\"}"
step 'Cursor accepted revision' solve_review "{\"card_id\":\"$fix\",\"reviewer\":\"cursor\",\"accept\":true,\"edge_cases_checked\":true}"
step 'Handoff summary generated' solve_handoff_summary "{\"card_id\":\"$fix\"}"
step 'Claude released file lease' lease_release "{\"path\":$path_json,\"agent\":\"claude\"}"
step 'Blind card opened' solve_create "{\"card_id\":\"$blind\",\"goal\":\"Compare independent approaches to the tracked file\",\"mode\":\"blind\",\"scope\":[$path_json]}"
step 'Claude proposed a blind plan' solve_plan "{\"card_id\":\"$blind\",\"agent\":\"claude\",\"hash\":\"claude-$id\",\"plan_text\":\"1. Validate HEAD line bounds before reading.\\n2. Verify non-empty verbatim quotes against the tracked blob.\\n3. Add regression tests for empty and single-line files.\",\"edge_cases\":\"Empty and short files; validate HEAD line bounds\"}"
step 'Codex proposed an independent blind plan' solve_plan "{\"card_id\":\"$blind\",\"agent\":\"codex\",\"hash\":\"codex-$id\",\"plan_text\":\"1. Reject binary and non-UTF-8 blobs up front.\\n2. Anchor diff review cleanly when citations are omitted.\\n3. Guard unusual paths against traversal and NUL bytes.\",\"edge_cases\":\"Unusual filenames and binary blobs; avoid unverified citations\"}"
step 'Cursor holds a live 120-second lease' lease_acquire "{\"card_id\":\"$blind\",\"path\":$path_json,\"agent\":\"cursor\",\"ttl_ms\":120000}"
step 'Chaos simulation passed' room_simulate '{"seed":42,"steps":60}'
# The documented MCP URL ends in /mcp; show its room's Web UI, including the selected port.
web_url=${url%/}
web_url=${web_url%/mcp}/
printf 'Demo ready: open %s and click Approve Plan on %s.\n' "$web_url" "$blind"
