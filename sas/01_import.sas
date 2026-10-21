/* Reference only · not executed in this demo                                  */
/* SYNTHETIC DATA · for training only · no OSFI or OCA data                    */
/* Stand-in for the ESDC flat-file import and the CRA XPT read on HQOCASAS1.    */
/* Layout: config/earnings_layout.json. Positions are SAS 1-based (@n).         */

%let record_year = 2025;
%let raw_root    = /sas/oca/raw;      /* lh_oca Files/raw: landed as received */

LIBNAME bronze "/sas/oca/bronze";     /* SAS data library for bronze datasets */
LIBNAME cra XPORT "&raw_root./cra/cra_2025.xpt";   /* SAS transport (XPT) library */

/* 1. Fixed-width earnings file: LRECL=53, one record per person and year.     */
/*    TRUNCOVER keeps a short last record from failing the read.               */
DATA bronze.earnings;
  INFILE "&raw_root./esdc/earnings_2025.txt" LRECL=53 TRUNCOVER;

  /* File order, kept so that rejects can point back to the source line */
  line_no = _N_;

  INPUT
    @1  person_id   $10.
    @11 birth_year  4.
    @15 sex         $1.
    @16 province    $2.
    @18 record_year 4.
    @22 empl_earn   11.      /* blank field -> missing numeric */
    @33 self_earn   11.
    @44 contrib_ee  9.
    @53 status      $1.;

  FORMAT empl_earn self_earn contrib_ee 12.2;
RUN;

/* Counts reconcile: file lines = table rows (checked again in nb_sas_01) */
PROC SQL;
  SELECT COUNT(*) AS bronze_rows
  FROM bronze.earnings
  WHERE record_year = &record_year;
QUIT;

/* 2. CRA SAS transport file: member CRA2025, XPT version 5                    */
DATA bronze.cra_2025;
  SET cra.cra2025;
RUN;

PROC CONTENTS DATA=bronze.cra_2025;
RUN;
