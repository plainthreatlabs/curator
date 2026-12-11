# Checks one Compose file: every image pinned to a version, and every service with no-new-privileges,
# cap_drop and a memory limit. Run in CI (.github/workflows/ci.yml); prints "file:service: finding" lines
# and exits 1 if there are any.
# Reviewed exceptions come from the allow file (-v allow=<path>, .composecheck in the repo root): lines of
#   <compose file path>:<service>  <rule>  # reason   with rule = unpinned | no-new-privileges | cap_drop | mem_limit
# It reads the text, not the YAML: a service is a key indented two spaces under "services:". Settings a
# service takes from a top-level block with a merge key (<<: *anchor) are counted.

BEGIN {
    while (allow != "" && (getline line < allow) > 0) {
        sub(/#.*/, "", line)
        if (split(line, a, " ") >= 2) ok[a[1] " " a[2]] = 1
    }
    bad = 0
}

function finish(   key) {
    if (svc == "") return
    key = FILENAME ":" svc
    if (image != "" && !built && !pinned(image) && !((key " unpinned") in ok)) report("image not pinned to a version: " image)
    if (!nnp && !((key " no-new-privileges") in ok)) report("no 'no-new-privileges' in security_opt")
    if (!capdrop && !((key " cap_drop") in ok)) report("no cap_drop")
    if (!mem && !((key " mem_limit") in ok)) report("no memory limit (mem_limit)")
    svc = ""
}

function report(msg) {
    print FILENAME ":" svc ": " msg
    bad = 1
}

# Pinned: a digest, or a tag that is not "latest". The tag is what follows the last ":" after the last "/".
function pinned(img,   last, n, parts) {
    if (img ~ /@sha256:/) return 1
    n = split(img, parts, "/")
    last = parts[n]
    if (last !~ /:/) return 0
    sub(/^.*:/, "", last)
    return last != "" && last != "latest"
}

{ sub(/\r$/, "") }

/^[^ #]/ {
    finish()
    inservices = ($0 ~ /^services:/)
    anchor = ""
    if (match($0, /&[A-Za-z0-9_-]+/)) anchor = substr($0, RSTART + 1, RLENGTH - 1)
    next
}

# Inside a top-level block that has an anchor: remember which of the settings it carries.
anchor != "" && $0 !~ /^[ \t]*#/ {
    if ($0 ~ /no-new-privileges/) a_nnp[anchor] = 1
    if ($0 ~ /^  cap_drop:/) a_cap[anchor] = 1
    if ($0 ~ /^  mem_limit:/) a_mem[anchor] = 1
}

inservices && /^  [A-Za-z0-9_.-]+:[ \t]*(#.*)?$/ {
    finish()
    svc = $1
    sub(/:.*/, "", svc)
    image = ""; built = 0; nnp = 0; capdrop = 0; mem = 0
    next
}

svc != "" {
    if ($0 ~ /^[ \t]*#/) next
    if ($0 ~ /^    image:/) {
        image = $2
        gsub(/["']/, "", image)
    }
    if ($0 ~ /^    build:/) built = 1
    if ($0 ~ /^    <<:/) {
        rest = $0
        while (match(rest, /[*][A-Za-z0-9_-]+/)) {
            name = substr(rest, RSTART + 1, RLENGTH - 1)
            if (name in a_nnp) nnp = 1
            if (name in a_cap) capdrop = 1
            if (name in a_mem) mem = 1
            rest = substr(rest, RSTART + RLENGTH)
        }
    }
    if ($0 ~ /no-new-privileges/) nnp = 1
    if ($0 ~ /^    cap_drop:/) capdrop = 1
    # mem_limit, or the newer deploy.resources.limits.memory (a reservation alone is not a limit)
    if ($0 ~ /^    mem_limit:/ || $0 ~ /^        limits:/) mem = 1
}

END {
    finish()
    exit bad
}
