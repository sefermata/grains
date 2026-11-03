#!/bin/bash
#
# Rebuild the Word versions of the CSCI 52 deliverables from their markdown
# sources, so they can be uploaded to Canvas.
#
# Usage:  ./rebuild.sh          (from csci52-project/)
#
# !!! PROPOSAL.docx is NOT built here, and must not be added below. The
# !!! proposal is written directly in Word -- that .docx is the original and
# !!! the only copy of its current wording. Anything this script builds is
# !!! overwritten on every run, so listing it here would destroy it.
# !!! PROPOSAL.md is the earlier markdown draft, kept for reference only.
#
# For files this script does build: the .md is the original you edit, and the
# .docx is produced from it and overwritten each run.
#
# Styling. Markdown cannot express fonts or spacing, so pandoc takes those
# from reference.docx when told to: 12pt, double-spaced, 1 inch margins.
# Not every deliverable wants that, which is what the case block below is for:
#
#   REPORT.md    -- reference.docx. The final report explicitly requires 12pt,
#                   double-spaced, 1" margins, with a 5-page maximum.

# Run from this script's own directory, so it works from anywhere.
cd "$(dirname "$0")" || exit 1

# The markdown files to convert. REPORT.md is skipped until it is written.
# Never add PROPOSAL.md -- see the warning at the top of this file.
sources=(REPORT.md)

failures=0
built=0

for source in "${sources[@]}"; do
    if [ ! -f "$source" ]; then
        echo
        echo "--- skipping ${source}, not written yet"
        continue
    fi

    output="${source%.md}.docx"

    # Pick the styling for this particular file. See the note at the top.
    case "$source" in
        REPORT.md)
            if [ -f reference.docx ]; then
                style=(--reference-doc=reference.docx)
                spacing="double-spaced via reference.docx"
            else
                style=()
                spacing="DEFAULT -- reference.docx is missing, so this is not"
                spacing="${spacing} double-spaced as the report requires"
            fi
            ;;
        *)
            style=()
            spacing="single-spaced (pandoc defaults)"
            ;;
    esac

    echo
    echo "==> ${source} -> ${output}"
    echo "    ${spacing}"

    if pandoc "$source" "${style[@]}" -o "$output"; then
        # A rough page guide only: ~500 words per page single-spaced, ~250
        # double-spaced, and tables and headings do not follow either rule.
        # No substitute for opening the file and looking at the page count.
        words=$(wc -w < "$source" | tr -d ' ')
        echo "    done -- ${words} words in the source"
        built=$((built + 1))
    else
        echo
        echo "!!! pandoc failed on ${source}. The old ${output} is unchanged."
        failures=$((failures + 1))
    fi
done

echo
if [ "$failures" -eq 0 ]; then
    echo "All good -- ${built} file(s) rebuilt."
    echo "Open the .docx and check the real page count before uploading."
else
    echo "${failures} file(s) failed. See the output above."
fi
echo

exit "$failures"
