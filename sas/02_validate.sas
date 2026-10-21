/* Reference only · not executed in this demo                                  */
/* SYNTHETIC DATA · for training only · no OSFI or OCA data                    */
/* Validation rules as in config/validation_rules.json, one block per rule.    */
/* Each rule is tested on every row, as oca_helpers.rules does in Python, so a  */
/* row that fails two rules is written to rejects twice and counted once.      */

%let record_year = 2025;

LIBNAME bronze "/sas/oca/bronze";
LIBNAME silver "/sas/oca/silver";
LIBNAME ref    "/sas/oca/ref";

/* Maximum employee contribution for the record year (illustrative plan, scenario A) */
PROC SQL NOPRINT;
  SELECT ROUND(contribution_rate_ee * (max_pensionable_earnings - basic_exemption), 0.01)
    INTO :max_contrib TRIMMED
  FROM ref.plan_parameters
  WHERE year = &record_year AND scenario = 'A';
QUIT;
%put NOTE: max_contrib_ee = &max_contrib;

/* Rules neg_empl_earn, missing_empl_earn, birth_year_range, contrib_above_max:  */
/* row-level IF tests, one OUTPUT per failed rule                               */
DATA work.rejects;
  SET bronze.earnings(WHERE=(record_year = &record_year));
  LENGTH rule_name $ 32;

  /* Rule neg_empl_earn. The spec reads IF empl_earn < 0. In SAS a missing numeric */
  /* is smaller than any number, so a blank field would also satisfy that test.    */
  /* NOT MISSING keeps blanks out of this rule; missing_empl_earn owns them.       */
  IF NOT MISSING(empl_earn) AND empl_earn < 0 THEN DO;
    rule_name = 'neg_empl_earn';
    OUTPUT;
  END;

  /* Rule missing_empl_earn: blank field in the source file */
  IF MISSING(empl_earn) THEN DO;
    rule_name = 'missing_empl_earn';
    OUTPUT;
  END;

  /* Rule birth_year_range: outside 1925 to 2009 (a missing birth year also fails) */
  IF birth_year < 1925 OR birth_year > 2009 THEN DO;
    rule_name = 'birth_year_range';
    OUTPUT;
  END;

  /* Rule contrib_above_max: employee contribution above the illustrative maximum */
  IF contrib_ee > &max_contrib THEN DO;
    rule_name = 'contrib_above_max';
    OUTPUT;
  END;
RUN;

/* Rule invalid_province: anti-join to ref.provinces */
PROC SQL;
  CREATE TABLE work.rej_province AS
  SELECT b.*, 'invalid_province' AS rule_name
  FROM bronze.earnings(WHERE=(record_year = &record_year)) AS b
  WHERE b.province NOT IN (SELECT code FROM ref.provinces);
QUIT;

PROC APPEND BASE=work.rejects DATA=work.rej_province FORCE;
RUN;

/* Rule dup_person_year: later occurrences of (person_id, record_year) in line order. */
/* Sorting by line_no inside the key keeps the first occurrence, as in Python.       */
PROC SORT DATA=bronze.earnings(WHERE=(record_year = &record_year)) OUT=work.by_key;
  BY person_id record_year line_no;
RUN;

DATA work.rej_dup;
  SET work.by_key;
  BY person_id record_year;
  IF NOT FIRST.record_year THEN DO;
    rule_name = 'dup_person_year';
    OUTPUT;
  END;
RUN;

PROC APPEND BASE=work.rejects DATA=work.rej_dup FORCE;
RUN;

/* PROC SQL duplicate check, as a cross-check on the rule */
PROC SQL;
  SELECT person_id, record_year, COUNT(*) AS copies
  FROM bronze.earnings
  WHERE record_year = &record_year
  GROUP BY person_id, record_year
  HAVING COUNT(*) > 1;
QUIT;

/* Silver: rows that fail no rule. SUM() ignores missing values, the same as        */
/* oca_helpers.sas_compat.sas_sum. age_band uses the bands of oca_helpers.projection. */
PROC SQL;
  CREATE TABLE work.clean AS
  SELECT *
  FROM bronze.earnings(WHERE=(record_year = &record_year))
  WHERE line_no NOT IN (SELECT line_no FROM work.rejects);
QUIT;

DATA silver.silver_earnings;
  SET work.clean;
  total_earn = SUM(empl_earn, self_earn);
  age = &record_year - birth_year;
  IF      age <= 24 THEN age_band = '01';
  ELSE IF age <= 34 THEN age_band = '02';
  ELSE IF age <= 44 THEN age_band = '03';
  ELSE IF age <= 54 THEN age_band = '04';
  ELSE IF age <= 64 THEN age_band = '05';
  ELSE                   age_band = '06';
  DROP age;
RUN;

/* Control totals: bronze rows = silver rows + distinct rejected rows */
PROC SQL NOPRINT;
  SELECT COUNT(*) INTO :bronze_rows TRIMMED
  FROM bronze.earnings
  WHERE record_year = &record_year;

  SELECT COUNT(*) INTO :silver_rows TRIMMED
  FROM silver.silver_earnings;

  SELECT COUNT(DISTINCT line_no) INTO :rejected_rows TRIMMED
  FROM work.rejects;
QUIT;

%put NOTE: bronze=&bronze_rows silver=&silver_rows distinct_rejected=&rejected_rows;

%macro balance_check;
  %if %eval(&bronze_rows) ne %eval(&silver_rows + &rejected_rows) %then %do;
    %put ERROR: control totals do not balance;
    %abort cancel;
  %end;
%mend balance_check;
%balance_check;

/* PROC FREQ: rejects by rule */
PROC FREQ DATA=work.rejects;
  TABLES rule_name / NOCUM;
RUN;
