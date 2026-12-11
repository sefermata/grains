#!/bin/bash
#
# Contributors: Sarah Foster (sole author)
#
# ImmunoLabs -- Epitope Provenance Database (EPD)
# CSCI 52 final project -- user interface.
#
# A menu-driven front end over the PostgreSQL database. SQL is the backend;
# this script is the operator's console: it builds the database, loads it,
# runs the demonstration, and answers the common questions without the user
# having to remember any SQL.
#
# Usage:
#     bash run.sh
#
# Run it from the directory that holds the sql/ folder. It uses whatever psql
# connection the environment already provides, which on the school server is
# the logged-in account's own database.

# Fail on an unset variable or a failed pipe, so a broken step is visible
# rather than silently skipped.
set -u -o pipefail

SQL_DIR="$(cd "$(dirname "$0")" && pwd)/sql"

# psql flags used throughout:
#   -v ON_ERROR_STOP=1  stop at the first error instead of running on
#   -q                  quiet; suppress the "CREATE TABLE" chatter
PSQL="psql -v ON_ERROR_STOP=1"


# ---------------------------------------------------------------------------
# Password, asked once
# ---------------------------------------------------------------------------
# Every psql call is a separate connection, so without this the server asks
# for the password at every step of the menu. Asking once and exporting
# PGPASSWORD for this script's own session covers all of them.
#
# Nothing is written to disk and nothing enters shell history: read -s keeps
# the typed characters off the screen, and the variable lives only as long as
# this script runs. If ~/.pgpass already exists, psql uses that and this is
# skipped.
#
# Not done here: putting the password on the psql command line. That would
# make it visible to anyone running ps on a shared machine.

ask_for_password() {
    if [ -n "${PGPASSWORD:-}" ] || [ -f "$HOME/.pgpass" ]; then
        return 0
    fi

    echo
    read -rsp "PostgreSQL password for $(whoami): " PGPASSWORD
    echo
    export PGPASSWORD

    # Check it before the menu opens, so a typo fails here with a clear
    # message rather than halfway through a build.
    if ! psql -tAc "SELECT 1" >/dev/null 2>&1; then
        echo "Could not connect with that password."
        unset PGPASSWORD
        return 1
    fi
}

if ! ask_for_password; then
    echo "Run the script again, or set up ~/.pgpass. Exiting."
    exit 1
fi


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

pause() {
    echo
    read -r -p "Press Enter to return to the menu... " _
}

banner() {
    echo
    echo "==================================================================="
    echo " $1"
    echo "==================================================================="
    echo
}

# Run one script file and report plainly whether it worked.
run_script() {
    local file="$1"
    local label="$2"

    if [ ! -f "$SQL_DIR/$file" ]; then
        echo "ERROR: $SQL_DIR/$file not found."
        return 1
    fi

    banner "$label"
    if $PSQL -f "$SQL_DIR/$file"; then
        echo
        echo "OK -- $file completed."
    else
        echo
        echo "FAILED -- $file stopped on an error. Nothing further was run."
        return 1
    fi
}

# Run one query passed as a string.
run_query() {
    echo
    $PSQL -c "SET search_path TO epd, public; $1"
}

# Check the database is actually built before offering to query it.
database_ready() {
    $PSQL -tAc "SELECT 1 FROM information_schema.tables
                 WHERE table_schema='epd' AND table_name='epitope'" \
        2>/dev/null | grep -q 1
}


# ---------------------------------------------------------------------------
# Menu actions
# ---------------------------------------------------------------------------

build_all() {
    banner "Full build: schema, data, programmability, security"
    echo "This drops and rebuilds the epd schema from scratch."
    echo
    read -r -p "Continue? [y/N] " reply
    case "$reply" in
        [Yy]*) ;;
        *) echo "Cancelled."; return 0 ;;
    esac

    run_script "01_schema.sql"          "1 of 4 -- schema (DDL)"           || return 1
    run_script "02_data.sql"            "2 of 4 -- sample data (DML)"      || return 1
    run_script "03_programmability.sql" "3 of 4 -- views, functions, triggers" || return 1
    run_script "04_security.sql"        "4 of 4 -- privileges (DCL)"       || return 1

    banner "Build complete"
    run_query "SELECT * FROM fn_panel_summary();"
}

show_summary() {
    banner "Panel summary"
    run_query "SELECT * FROM fn_panel_summary();"
    echo
    echo "Toxic versus safe:"
    run_query "SELECT * FROM v_toxic_vs_safe;"
}

browse_epitopes() {
    banner "The epitope panel"
    run_query "
        SELECT epitope_id, canonical_name, core_9mer, grain, grain_status,
               form, category, presented_by, n_citations
        FROM v_epitope_provenance
        ORDER BY grain_status, epitope_id;"
}

search_by_grain() {
    banner "Search by grain"
    echo "Grains in the database:"
    run_query "SELECT common_name, status FROM grain ORDER BY status, common_name;"
    echo
    read -r -p "Grain name (or part of one): " term

    if [ -z "$term" ]; then
        echo "Nothing entered."
        return 0
    fi

    # The value is passed as a parameter, not pasted into the SQL text, so a
    # quote or a semicolon in the input cannot change the statement.
    echo
    $PSQL -v term="$term" <<'SQL'
SET search_path TO epd, public;
SELECT common_name, species, status, confidence, n_proteins, n_reviewed
FROM v_grain_coverage
WHERE common_name ILIKE '%' || :'term' || '%'
ORDER BY common_name;

SELECT epitope_id, canonical_name, core_9mer, form, category
FROM v_epitope_provenance
WHERE grain ILIKE '%' || :'term' || '%'
ORDER BY epitope_id;
SQL
}

show_accuracy() {
    banner "Modeling accuracy, and the circularity check"
    run_query "
        SELECT condition_label, template_pdb, core_rmsd_best,
               within_crystal_floor, template_in_own_library, verdict
        FROM v_circular_validation
        ORDER BY core_rmsd_best NULLS LAST;"
}

show_coverage() {
    banner "Proteome coverage by grain"
    run_query "
        SELECT common_name, species, status, n_proteins, n_reviewed, mean_length
        FROM v_grain_coverage
        ORDER BY n_proteins DESC, common_name;"
}

show_security() {
    banner "Privileges"
    run_query "
        SELECT grantee, table_name,
               string_agg(DISTINCT privilege_type, ', '
                          ORDER BY privilege_type) AS privileges
        FROM information_schema.role_table_grants
        WHERE table_schema = 'epd'
        GROUP BY grantee, table_name
        ORDER BY grantee, table_name;"
}

verify_epitope() {
    banner "Change a verification status"
    echo "This goes through sp_set_verification, which requires a reason and"
    echo "validates the cited paper. The change is recorded in"
    echo "verification_audit automatically -- there is no unaudited path."
    echo

    run_query "SELECT epitope_id, canonical_name, is_verified
               FROM epitope ORDER BY epitope_id;"

    echo
    read -r -p "Epitope id (e.g. E10): " eid
    read -r -p "Set verified to [true/false]: " flag
    read -r -p "Evidence PMID (blank for none): " pmid
    read -r -p "Reason: " reason

    if [ -z "$eid" ] || [ -z "$flag" ] || [ -z "$reason" ]; then
        echo "Epitope, flag and reason are all required. Nothing changed."
        return 0
    fi

    local pmid_sql="NULL"
    if [ -n "$pmid" ]; then
        pmid_sql="$pmid"
    fi

    echo
    $PSQL -v eid="$eid" -v flag="$flag" -v reason="$reason" <<SQL
SET search_path TO epd, public;
CALL sp_set_verification(:'eid', :'flag'::boolean, $pmid_sql, :'reason');
SELECT epitope_id, old_verified, new_verified, evidence_pmid,
       changed_by, changed_at, reason
FROM verification_audit
ORDER BY audit_id DESC
LIMIT 5;
SQL
}

ad_hoc() {
    banner "SQL prompt"
    echo "Opening psql with the search path already set to epd."
    echo "Type \\q to come back to this menu."
    echo
    PGOPTIONS="--search_path=epd,public" psql
}


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

while true; do
    clear
    cat <<'MENU'
===================================================================
  ImmunoLabs -- Epitope Provenance Database
  CSCI 52 final project | Sarah Foster
===================================================================

  BUILD
    1) Build the whole database (schema, data, logic, security)
    2) Rebuild the schema only          (01_schema.sql)
    3) Reload the sample data           (02_data.sql)
    4) Reinstall views and triggers     (03_programmability.sql)
    5) Reapply privileges               (04_security.sql)

  EXPLORE
    6) Panel summary
    7) Browse the epitope panel
    8) Search by grain
    9) Proteome coverage by grain
   10) Modeling accuracy and circularity check
   11) Privileges currently granted

  OPERATE
   12) Change a verification status (audited)
   13) Run the full demonstration       (05_queries.sql)
   14) Open a psql prompt

    0) Quit

MENU

    if ! database_ready; then
        echo "  NOTE: the epd schema is not built yet. Start with option 1."
        echo
    fi

    read -r -p "Enter your choice: " choice

    case "$choice" in
        1)  build_all;                      pause ;;
        2)  run_script "01_schema.sql"          "Schema (DDL)";            pause ;;
        3)  run_script "02_data.sql"            "Sample data (DML)";       pause ;;
        4)  run_script "03_programmability.sql" "Views, functions, triggers"; pause ;;
        5)  run_script "04_security.sql"        "Privileges (DCL)";        pause ;;
        6)  show_summary;                   pause ;;
        7)  browse_epitopes;                pause ;;
        8)  search_by_grain;                pause ;;
        9)  show_coverage;                  pause ;;
        10) show_accuracy;                  pause ;;
        11) show_security;                  pause ;;
        12) verify_epitope;                 pause ;;
        13) run_script "05_queries.sql"     "Full demonstration";          pause ;;
        14) ad_hoc;                         pause ;;
        0)  echo; echo "Goodbye."; exit 0 ;;
        *)  echo; echo "Not a choice on the menu: $choice"; pause ;;
    esac
done
