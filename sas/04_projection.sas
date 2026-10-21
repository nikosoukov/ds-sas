/* Reference only · not executed in this demo                                  */
/* SYNTHETIC DATA · for training only · no OSFI or OCA data                    */
/* Projection of employee contributions, 2026 to 2035, scenarios A and B.       */
/* Earnings growth (3 percent a year) and plan parameters are illustrative.     */
/* They are not official CPP, EI or OAS values.                                 */

%let record_year = 2025;
%let scenario    = B;
%let out_root    = /sas/oca/outputs;

LIBNAME silver "/sas/oca/silver";
LIBNAME ref    "/sas/oca/ref";
LIBNAME gold   "/sas/oca/gold";

/* 1. Groups: province x sex x age band, with head count and mean earnings */
PROC SQL;
  CREATE TABLE work.groups AS
  SELECT province,
         sex,
         age_band,
         COUNT(total_earn)             AS n,
         ROUND(MEAN(total_earn), 0.01) AS mean_total_earn
  FROM silver.silver_earnings
  WHERE record_year = &record_year
  GROUP BY province, sex, age_band
  ORDER BY province, sex, age_band;
QUIT;

/* 2. Plan parameters for the projection years (one row per year and scenario) */
DATA work.plan;
  SET ref.plan_parameters;
  WHERE year BETWEEN 2026 AND 2035;
RUN;

/* 3. Projection: an ARRAY of scenarios, a DO loop over the years, and one output */
/*    row per group, year and scenario. Plan values come from a hash lookup.      */
DATA work.projection (KEEP=record_year province sex age_band proj_year scenario
                           n_persons per_person contrib_total);
  ARRAY scen{2} $1 _TEMPORARY_ ('A' 'B');

  IF _N_ = 1 THEN DO;
    DECLARE HASH plan (dataset: 'work.plan');
    plan.defineKey('year', 'scenario');
    plan.defineData('max_pensionable_earnings', 'basic_exemption', 'contribution_rate_ee');
    plan.defineDone();
  END;

  SET work.groups;
  record_year = &record_year;

  DO proj_year = 2026 TO 2035;
    growth = 1.03 ** (proj_year - &record_year);     /* illustrative 3 percent a year */

    DO i = 1 TO DIM(scen);
      scenario = scen{i};
      rc = plan.find(key: proj_year, key: scenario);
      IF rc NE 0 THEN PUT 'ERROR: no plan row for ' proj_year= scenario=;

      mean_y        = mean_total_earn * growth;
      base          = MAX(0, MIN(mean_y, max_pensionable_earnings) - basic_exemption);
      per_person    = ROUND(contribution_rate_ee * base, 0.01);
      n_persons     = n;
      contrib_total = ROUND(n * per_person, 0.01);
      OUTPUT;
    END;
  END;
RUN;

/* 4. Gold table: replace this record year and scenario only (create on first run) */
PROC SQL;
  DELETE FROM gold.projection
  WHERE record_year = &record_year AND scenario = "&scenario";

  INSERT INTO gold.projection
    SELECT * FROM work.projection
    WHERE scenario = "&scenario";
QUIT;

/* 5. Interface file: one D record per group and year, then one T trailer */
DATA work.iface;
  SET work.projection (WHERE=(scenario = "&scenario"));
RUN;

DATA _NULL_;
  SET work.iface END=last;
  FILE "&out_root./interface/projection_input_&record_year._&scenario..txt" LRECL=40 PAD;

  /* Running totals for the trailer (SUM statements are retained across rows) */
  n_detail    + 1;
  grand_total + contrib_total;

  /* Detail record. Positions follow config/interface_layout.json */
  PUT @1  'D'
      @2  province      $2.
      @4  sex           $1.
      @5  age_band      $2.
      @7  proj_year     4.
      @11 scenario      $1.
      @12 n_persons     9.
      @21 contrib_total 14.2;

  /* Trailer: T in column 1, record count and grand total. Filler stays blank. */
  IF last THEN DO;
    PUT @1 'T' @12 n_detail 9. @21 grand_total 14.2;
  END;
RUN;

%put NOTE: interface written for scenario &scenario, record year &record_year;
