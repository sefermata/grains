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
#
# docs/NORMALIZATION.md and docs/DATA_DICTIONARY.md are the Database Design
# deliverable, alongside the ER diagram. Both are safe to overwrite: they are
# themselves generated, by make_normalization.py and make_data_dictionary.py.
# Run those two first if the schema has changed.
#
# Both are wide tables -- set the page to landscape in Word before printing.
# !!! docs/DATA_DICTIONARY.md and docs/NORMALIZATION.md were removed from this
# !!! list on 2026-11-30. Both .docx files are now hand-formatted in Word --
# !!! landscape, table styles, column widths, and a Constraints column -- and
# !!! that formatting exists nowhere else. They have the same status as
# !!! PROPOSAL.docx: the .docx is the original. Do not add them back.
# !!!
# !!! The .md files are still generated, by make_data_dictionary.py and
# !!! make_normalization.py, and are still worth regenerating -- they are the
# !!! place to read correct, current text to copy into Word. They just no
# !!! longer build over the top of the Word files.
sources=(REPORT.md)

failures=0
skipped=0
built=0

for source in "${sources[@]}"; do
    if [ ! -f "$source" ]; then
        echo
        echo "--- skipping ${source}, not written yet"
        continue
    fi

    output="${source%.md}.docx"

    # Refuse to clobber hand edits. If the .docx is newer than the .md it came
    # from, someone has been editing it in Word since it was built, and those
    # edits exist nowhere else. This is the failure that destroyed a
    # hand-edited PROPOSAL.docx once; it is cheaper to check than to remember.
    if [ -f "$output" ] && [ "$output" -nt "$source" ]; then
        echo
        echo "--- SKIPPING ${output}"
        echo "    It is newer than ${source}, so it has been edited in Word."
        echo "    Rebuilding would throw those edits away."
        echo "    To rebuild anyway, delete ${output} first, or run:"
        echo "        touch ${source}"
        skipped=$((skipped + 1))
        continue
    fi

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
        # Give the .docx the same timestamp as the .md it was built from, so
        # a freshly built file is never mistaken for a hand-edited one. Any
        # later save from Word moves it forward, which is what the skip check
        # above looks for.
        touch -r "$source" "$output"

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
    echo "All good -- ${built} file(s) rebuilt, ${skipped} left alone."
    echo "Open the .docx and check the real page count before uploading."
else
    echo "${failures} file(s) failed. See the output above."
fi
echo

exit "$failures"
