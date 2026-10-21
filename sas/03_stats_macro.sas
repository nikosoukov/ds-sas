/* Reference only · not executed in this demo                                  */
/* SYNTHETIC DATA · for training only · no OSFI or OCA data                    */
/* %stats: one macro call per program and record year. Mirrors deck slide 25.  */

%let base = /sas/oca;

LIBNAME silver "&base./silver";
LIBNAME gold   "&base./gold";

%macro stats(year=, prog=);

  /* PROC MEANS: one row per province and sex. N(total_earn) counts non-missing values. */
  PROC MEANS DATA=silver.silver_earnings(WHERE=(record_year = &year)) NWAY NOPRINT;
    CLASS province sex;
    VAR total_earn contrib_ee;
    OUTPUT OUT=work.stats_&year (DROP=_type_ _freq_)
      N(total_earn)=n
      MEAN(total_earn)=mean_total_earn
      MEDIAN(contrib_ee)=median_contrib_ee
      SUM(contrib_ee)=sum_contrib_ee;
  RUN;

  /* Round to cents with SAS ROUND (halves away from zero) and keep the gold layout */
  DATA work.gold_&year;
    SET work.stats_&year;
    record_year       = &year;
    mean_total_earn   = ROUND(mean_total_earn, 0.01);
    median_contrib_ee = ROUND(median_contrib_ee, 0.01);
    sum_contrib_ee    = ROUND(sum_contrib_ee, 0.01);
    FORMAT mean_total_earn median_contrib_ee sum_contrib_ee 12.2;
    KEEP province sex record_year n mean_total_earn median_contrib_ee sum_contrib_ee;
  RUN;

  /* Gold table: replace this record year only, keep the other years */
  PROC SQL;
    DELETE FROM gold.stats_by_prov_sex WHERE record_year = &year;
    INSERT INTO gold.stats_by_prov_sex
      SELECT * FROM work.gold_&year;
  QUIT;

  /* PROC FREQ: province x sex counts, the same cell grid as the N column */
  PROC FREQ DATA=silver.silver_earnings(WHERE=(record_year = &year)) NOPRINT;
    TABLES province*sex / OUT=work.counts_&year (DROP=PERCENT);
  RUN;

  /* PROC TRANSPOSE: provinces as rows, sex as columns (mean earnings) */
  PROC SORT DATA=work.gold_&year OUT=work.gold_sorted;
    BY province;
  RUN;

  PROC TRANSPOSE DATA=work.gold_sorted OUT=work.mean_wide (DROP=_name_) PREFIX=sex_;
    BY province;
    ID sex;
    VAR mean_total_earn;
  RUN;

  /* PROC EXPORT: one workbook, one sheet per table. PROC EXPORT does not freeze */
  /* the header row; the Python version does.                                    */
  PROC EXPORT DATA=work.gold_&year
    OUTFILE="&base./outputs/stats_&year..xlsx" DBMS=XLSX REPLACE;
    SHEET="stats";
  RUN;

  PROC EXPORT DATA=work.counts_&year
    OUTFILE="&base./outputs/stats_&year..xlsx" DBMS=XLSX;
    SHEET="counts_n";
  RUN;

  PROC EXPORT DATA=work.mean_wide
    OUTFILE="&base./outputs/stats_&year..xlsx" DBMS=XLSX;
    SHEET="mean_wide";
  RUN;

  %put NOTE: &prog. statistics for &year complete;

%mend stats;

%stats(year=2025, prog=cpp);
