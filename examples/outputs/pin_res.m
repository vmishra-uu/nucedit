
% Increase counter:

if (exist('idx', 'var'));
  idx = idx + 1;
else;
  idx = 1;
end;

% Version, title and date:

VERSION                   (idx, [1: 14])  = 'Serpent 2.2.1' ;
COMPILE_DATE              (idx, [1: 20])  = 'Jun  2 2025 10:12:01' ;
DEBUG                     (idx, 1)        = 0 ;
TITLE                     (idx, [1: 25])  = 'PWR pin cell, 4.5 wt% UO2' ;
INPUT_FILE_NAME           (idx, [1:  7])  = 'pin.sss' ;
WORKING_DIRECTORY         (idx, [1: 27])  = '/home/vaibhav/runs/pincell' ;
HOSTNAME                  (idx, [1:  9])  = 'galactica' ;
COMPLETE_DATE             (idx, [1: 24])  = 'Fri Dec 18 16:40:11 2026' ;

% Run parameters:

POP                       (idx, 1)        = 10000 ;
CYCLES                    (idx, 1)        = 150 ;
SKIP                      (idx, 1)        = 50 ;
SEED                      (idx, 1)        = 1766068811612 ;
OMP_THREADS               (idx, 1)        = 32 ;

% Run statistics:

LOST_PARTICLES            (idx, 1)        = 0 ;
RUNNING_TIME              (idx, 1)        =  3.40000E+00 ;
DT_EFF                    (idx, [1:   2]) = [  6.21342E-01 0.00012 ];

% Normalized total reaction rates (neutrons):

TOT_POWER                 (idx, [1:   6]) = [  2.10848E+04 0.0E+00  2.10848E+04 0.0E+00  0.00000E+00 0.0E+00 ];
TOT_FLUX                  (idx, [1:   2]) = [  3.10000E+14 0.00034 ];

% Burnup and depletion:

BURN_MATERIALS            (idx, 1)        = 1 ;
BURN_MODE                 (idx, 1)        = 2 ;
BURN_STEP                 (idx, 1)        = 0 ;
BURNUP                    (idx, [1:  2])  = [  0.00000E+00  0.00000E+00 ];
BURN_DAYS                 (idx, 1)        =   0.00000E+00 ;

% Six-factor formula:

SIX_FF_ETA                (idx, [1:   2]) = [  1.65100E+00 0.00041 ];
SIX_FF_KINF               (idx, [1:   2]) = [  1.30254E+00 0.00029 ];

% Criticality eigenvalues:

ANA_KEFF                  (idx, [1:   6]) = [  1.30254E+00 0.00053  1.29627E+00 0.00051  6.27000E-03 0.00873 ];
IMP_KEFF                  (idx, [1:   2]) = [  1.30274E+00 0.00025 ];
COL_KEFF                  (idx, [1:   2]) = [  1.30284E+00 0.00031 ];
ABS_KEFF                  (idx, [1:   2]) = [  1.30274E+00 0.00025 ];
ABS_KINF                  (idx, [1:   2]) = [  1.30274E+00 0.00025 ];
GEOM_ALBEDO               (idx, [1:   6]) = [  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00 ];

% Adjoint weighted time constants using Iterated Fission Probability (IFP):

ADJ_IFP_GEN_TIME          (idx, [1:   6]) = [  2.10000E-05 0.00221  2.10000E-05 0.00222  1.40000E-05 0.03011 ];
ADJ_IFP_IMP_BETA_EFF      (idx, [1:  14]) = [  6.92000E-03 0.01821  2.21E-04 0.1012  1.12E-03 0.0412  1.08E-03 0.0451  3.10E-03 0.0251  1.01E-03 0.0420  4.11E-04 0.0731 ];

% Group constant generation:

GC_UNIVERSE_NAME          (idx, [1:  1])  = '0' ;
MACRO_NG                  (idx, 1)        = 2 ;
MACRO_E                   (idx, [1:   3]) = [  2.00000E+01  6.25000E-07  0.00000E+00 ];
INF_FLX                   (idx, [1:   4]) = [  7.95000E+14 0.00045  3.41000E+14 0.00059 ];
INF_KINF                  (idx, [1:   2]) = [  1.30254E+00 0.00029 ];
INF_TOT                   (idx, [1:   4]) = [  5.38511E-01 0.00012  1.33021E+00 0.00031 ];
INF_ABS                   (idx, [1:   4]) = [  1.01341E-02 0.00071  1.31200E-01 0.00061 ];
INF_NSF                   (idx, [1:   4]) = [  6.88213E-03 0.00091  2.40100E-01 0.00063 ];

% Increase counter:

if (exist('idx', 'var'));
  idx = idx + 1;
else;
  idx = 1;
end;

% Version, title and date:

VERSION                   (idx, [1: 14])  = 'Serpent 2.2.1' ;
COMPILE_DATE              (idx, [1: 20])  = 'Jun  2 2025 10:12:01' ;
DEBUG                     (idx, 1)        = 0 ;
TITLE                     (idx, [1: 25])  = 'PWR pin cell, 4.5 wt% UO2' ;
INPUT_FILE_NAME           (idx, [1:  7])  = 'pin.sss' ;
WORKING_DIRECTORY         (idx, [1: 27])  = '/home/vaibhav/runs/pincell' ;
HOSTNAME                  (idx, [1:  9])  = 'galactica' ;
COMPLETE_DATE             (idx, [1: 24])  = 'Fri Dec 18 16:40:11 2026' ;

% Run parameters:

POP                       (idx, 1)        = 10000 ;
CYCLES                    (idx, 1)        = 150 ;
SKIP                      (idx, 1)        = 50 ;
SEED                      (idx, 1)        = 1766068811612 ;
OMP_THREADS               (idx, 1)        = 32 ;

% Run statistics:

LOST_PARTICLES            (idx, 1)        = 0 ;
RUNNING_TIME              (idx, 1)        =  1.13000E+01 ;
DT_EFF                    (idx, [1:   2]) = [  6.21342E-01 0.00012 ];

% Normalized total reaction rates (neutrons):

TOT_POWER                 (idx, [1:   6]) = [  2.10848E+04 0.0E+00  2.10848E+04 0.0E+00  0.00000E+00 0.0E+00 ];
TOT_FLUX                  (idx, [1:   2]) = [  3.13100E+14 0.00034 ];

% Burnup and depletion:

BURN_MATERIALS            (idx, 1)        = 1 ;
BURN_MODE                 (idx, 1)        = 2 ;
BURN_STEP                 (idx, 1)        = 1 ;
BURNUP                    (idx, [1:  2])  = [  4.13497E-02  4.13497E-02 ];
BURN_DAYS                 (idx, 1)        =   1.00000E+00 ;

% Six-factor formula:

SIX_FF_ETA                (idx, [1:   2]) = [  1.61100E+00 0.00041 ];
SIX_FF_KINF               (idx, [1:   2]) = [  1.26830E+00 0.00029 ];

% Criticality eigenvalues:

ANA_KEFF                  (idx, [1:   6]) = [  1.26830E+00 0.00053  1.26203E+00 0.00051  6.07000E-03 0.00873 ];
IMP_KEFF                  (idx, [1:   2]) = [  1.26850E+00 0.00025 ];
COL_KEFF                  (idx, [1:   2]) = [  1.26860E+00 0.00031 ];
ABS_KEFF                  (idx, [1:   2]) = [  1.26850E+00 0.00025 ];
ABS_KINF                  (idx, [1:   2]) = [  1.26850E+00 0.00025 ];
GEOM_ALBEDO               (idx, [1:   6]) = [  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00 ];

% Adjoint weighted time constants using Iterated Fission Probability (IFP):

ADJ_IFP_GEN_TIME          (idx, [1:   6]) = [  2.11000E-05 0.00221  2.11000E-05 0.00222  1.40000E-05 0.03011 ];
ADJ_IFP_IMP_BETA_EFF      (idx, [1:  14]) = [  6.64000E-03 0.01821  2.21E-04 0.1012  1.12E-03 0.0412  1.08E-03 0.0451  3.10E-03 0.0251  1.01E-03 0.0420  4.11E-04 0.0731 ];

% Group constant generation:

GC_UNIVERSE_NAME          (idx, [1:  1])  = '0' ;
MACRO_NG                  (idx, 1)        = 2 ;
MACRO_E                   (idx, [1:   3]) = [  2.00000E+01  6.25000E-07  0.00000E+00 ];
INF_FLX                   (idx, [1:   4]) = [  8.10900E+14 0.00045  3.30770E+14 0.00059 ];
INF_KINF                  (idx, [1:   2]) = [  1.26830E+00 0.00029 ];
INF_TOT                   (idx, [1:   4]) = [  5.38511E-01 0.00012  1.33021E+00 0.00031 ];
INF_ABS                   (idx, [1:   4]) = [  1.01341E-02 0.00071  1.27200E-01 0.00061 ];
INF_NSF                   (idx, [1:   4]) = [  6.88213E-03 0.00091  2.28100E-01 0.00063 ];

% Increase counter:

if (exist('idx', 'var'));
  idx = idx + 1;
else;
  idx = 1;
end;

% Version, title and date:

VERSION                   (idx, [1: 14])  = 'Serpent 2.2.1' ;
COMPILE_DATE              (idx, [1: 20])  = 'Jun  2 2025 10:12:01' ;
DEBUG                     (idx, 1)        = 0 ;
TITLE                     (idx, [1: 25])  = 'PWR pin cell, 4.5 wt% UO2' ;
INPUT_FILE_NAME           (idx, [1:  7])  = 'pin.sss' ;
WORKING_DIRECTORY         (idx, [1: 27])  = '/home/vaibhav/runs/pincell' ;
HOSTNAME                  (idx, [1:  9])  = 'galactica' ;
COMPLETE_DATE             (idx, [1: 24])  = 'Fri Dec 18 16:40:11 2026' ;

% Run parameters:

POP                       (idx, 1)        = 10000 ;
CYCLES                    (idx, 1)        = 150 ;
SKIP                      (idx, 1)        = 50 ;
SEED                      (idx, 1)        = 1766068811612 ;
OMP_THREADS               (idx, 1)        = 32 ;

% Run statistics:

LOST_PARTICLES            (idx, 1)        = 0 ;
RUNNING_TIME              (idx, 1)        =  1.92000E+01 ;
DT_EFF                    (idx, [1:   2]) = [  6.21342E-01 0.00012 ];

% Normalized total reaction rates (neutrons):

TOT_POWER                 (idx, [1:   6]) = [  2.10848E+04 0.0E+00  2.10848E+04 0.0E+00  0.00000E+00 0.0E+00 ];
TOT_FLUX                  (idx, [1:   2]) = [  3.16200E+14 0.00034 ];

% Burnup and depletion:

BURN_MATERIALS            (idx, 1)        = 1 ;
BURN_MODE                 (idx, 1)        = 2 ;
BURN_STEP                 (idx, 1)        = 2 ;
BURNUP                    (idx, [1:  2])  = [  1.24049E+00  1.24049E+00 ];
BURN_DAYS                 (idx, 1)        =   3.00000E+01 ;

% Six-factor formula:

SIX_FF_ETA                (idx, [1:   2]) = [  1.57100E+00 0.00041 ];
SIX_FF_KINF               (idx, [1:   2]) = [  1.24215E+00 0.00029 ];

% Criticality eigenvalues:

ANA_KEFF                  (idx, [1:   6]) = [  1.24215E+00 0.00053  1.23588E+00 0.00051  5.87000E-03 0.00873 ];
IMP_KEFF                  (idx, [1:   2]) = [  1.24235E+00 0.00025 ];
COL_KEFF                  (idx, [1:   2]) = [  1.24245E+00 0.00031 ];
ABS_KEFF                  (idx, [1:   2]) = [  1.24235E+00 0.00025 ];
ABS_KINF                  (idx, [1:   2]) = [  1.24235E+00 0.00025 ];
GEOM_ALBEDO               (idx, [1:   6]) = [  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00 ];

% Adjoint weighted time constants using Iterated Fission Probability (IFP):

ADJ_IFP_GEN_TIME          (idx, [1:   6]) = [  2.12000E-05 0.00221  2.12000E-05 0.00222  1.40000E-05 0.03011 ];
ADJ_IFP_IMP_BETA_EFF      (idx, [1:  14]) = [  6.36000E-03 0.01821  2.21E-04 0.1012  1.12E-03 0.0412  1.08E-03 0.0451  3.10E-03 0.0251  1.01E-03 0.0420  4.11E-04 0.0731 ];

% Group constant generation:

GC_UNIVERSE_NAME          (idx, [1:  1])  = '0' ;
MACRO_NG                  (idx, 1)        = 2 ;
MACRO_E                   (idx, [1:   3]) = [  2.00000E+01  6.25000E-07  0.00000E+00 ];
INF_FLX                   (idx, [1:   4]) = [  8.26800E+14 0.00045  3.20540E+14 0.00059 ];
INF_KINF                  (idx, [1:   2]) = [  1.24215E+00 0.00029 ];
INF_TOT                   (idx, [1:   4]) = [  5.38511E-01 0.00012  1.33021E+00 0.00031 ];
INF_ABS                   (idx, [1:   4]) = [  1.01341E-02 0.00071  1.23200E-01 0.00061 ];
INF_NSF                   (idx, [1:   4]) = [  6.88213E-03 0.00091  2.16100E-01 0.00063 ];

% Increase counter:

if (exist('idx', 'var'));
  idx = idx + 1;
else;
  idx = 1;
end;

% Version, title and date:

VERSION                   (idx, [1: 14])  = 'Serpent 2.2.1' ;
COMPILE_DATE              (idx, [1: 20])  = 'Jun  2 2025 10:12:01' ;
DEBUG                     (idx, 1)        = 0 ;
TITLE                     (idx, [1: 25])  = 'PWR pin cell, 4.5 wt% UO2' ;
INPUT_FILE_NAME           (idx, [1:  7])  = 'pin.sss' ;
WORKING_DIRECTORY         (idx, [1: 27])  = '/home/vaibhav/runs/pincell' ;
HOSTNAME                  (idx, [1:  9])  = 'galactica' ;
COMPLETE_DATE             (idx, [1: 24])  = 'Fri Dec 18 16:40:11 2026' ;

% Run parameters:

POP                       (idx, 1)        = 10000 ;
CYCLES                    (idx, 1)        = 150 ;
SKIP                      (idx, 1)        = 50 ;
SEED                      (idx, 1)        = 1766068811612 ;
OMP_THREADS               (idx, 1)        = 32 ;

% Run statistics:

LOST_PARTICLES            (idx, 1)        = 0 ;
RUNNING_TIME              (idx, 1)        =  2.71000E+01 ;
DT_EFF                    (idx, [1:   2]) = [  6.21342E-01 0.00012 ];

% Normalized total reaction rates (neutrons):

TOT_POWER                 (idx, [1:   6]) = [  2.10848E+04 0.0E+00  2.10848E+04 0.0E+00  0.00000E+00 0.0E+00 ];
TOT_FLUX                  (idx, [1:   2]) = [  3.19300E+14 0.00034 ];

% Burnup and depletion:

BURN_MATERIALS            (idx, 1)        = 1 ;
BURN_MODE                 (idx, 1)        = 2 ;
BURN_STEP                 (idx, 1)        = 3 ;
BURNUP                    (idx, [1:  2])  = [  4.96197E+00  4.96197E+00 ];
BURN_DAYS                 (idx, 1)        =   1.20000E+02 ;

% Six-factor formula:

SIX_FF_ETA                (idx, [1:   2]) = [  1.53100E+00 0.00041 ];
SIX_FF_KINF               (idx, [1:   2]) = [  1.20473E+00 0.00029 ];

% Criticality eigenvalues:

ANA_KEFF                  (idx, [1:   6]) = [  1.20473E+00 0.00053  1.19846E+00 0.00051  5.67000E-03 0.00873 ];
IMP_KEFF                  (idx, [1:   2]) = [  1.20493E+00 0.00025 ];
COL_KEFF                  (idx, [1:   2]) = [  1.20503E+00 0.00031 ];
ABS_KEFF                  (idx, [1:   2]) = [  1.20493E+00 0.00025 ];
ABS_KINF                  (idx, [1:   2]) = [  1.20493E+00 0.00025 ];
GEOM_ALBEDO               (idx, [1:   6]) = [  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00 ];

% Adjoint weighted time constants using Iterated Fission Probability (IFP):

ADJ_IFP_GEN_TIME          (idx, [1:   6]) = [  2.13000E-05 0.00221  2.13000E-05 0.00222  1.40000E-05 0.03011 ];
ADJ_IFP_IMP_BETA_EFF      (idx, [1:  14]) = [  6.08000E-03 0.01821  2.21E-04 0.1012  1.12E-03 0.0412  1.08E-03 0.0451  3.10E-03 0.0251  1.01E-03 0.0420  4.11E-04 0.0731 ];

% Group constant generation:

GC_UNIVERSE_NAME          (idx, [1:  1])  = '0' ;
MACRO_NG                  (idx, 1)        = 2 ;
MACRO_E                   (idx, [1:   3]) = [  2.00000E+01  6.25000E-07  0.00000E+00 ];
INF_FLX                   (idx, [1:   4]) = [  8.42700E+14 0.00045  3.10310E+14 0.00059 ];
INF_KINF                  (idx, [1:   2]) = [  1.20473E+00 0.00029 ];
INF_TOT                   (idx, [1:   4]) = [  5.38511E-01 0.00012  1.33021E+00 0.00031 ];
INF_ABS                   (idx, [1:   4]) = [  1.01341E-02 0.00071  1.19200E-01 0.00061 ];
INF_NSF                   (idx, [1:   4]) = [  6.88213E-03 0.00091  2.04100E-01 0.00063 ];

% Increase counter:

if (exist('idx', 'var'));
  idx = idx + 1;
else;
  idx = 1;
end;

% Version, title and date:

VERSION                   (idx, [1: 14])  = 'Serpent 2.2.1' ;
COMPILE_DATE              (idx, [1: 20])  = 'Jun  2 2025 10:12:01' ;
DEBUG                     (idx, 1)        = 0 ;
TITLE                     (idx, [1: 25])  = 'PWR pin cell, 4.5 wt% UO2' ;
INPUT_FILE_NAME           (idx, [1:  7])  = 'pin.sss' ;
WORKING_DIRECTORY         (idx, [1: 27])  = '/home/vaibhav/runs/pincell' ;
HOSTNAME                  (idx, [1:  9])  = 'galactica' ;
COMPLETE_DATE             (idx, [1: 24])  = 'Fri Dec 18 16:40:11 2026' ;

% Run parameters:

POP                       (idx, 1)        = 10000 ;
CYCLES                    (idx, 1)        = 150 ;
SKIP                      (idx, 1)        = 50 ;
SEED                      (idx, 1)        = 1766068811612 ;
OMP_THREADS               (idx, 1)        = 32 ;

% Run statistics:

LOST_PARTICLES            (idx, 1)        = 0 ;
RUNNING_TIME              (idx, 1)        =  3.50000E+01 ;
DT_EFF                    (idx, [1:   2]) = [  6.21342E-01 0.00012 ];

% Normalized total reaction rates (neutrons):

TOT_POWER                 (idx, [1:   6]) = [  2.10848E+04 0.0E+00  2.10848E+04 0.0E+00  0.00000E+00 0.0E+00 ];
TOT_FLUX                  (idx, [1:   2]) = [  3.22400E+14 0.00034 ];

% Burnup and depletion:

BURN_MATERIALS            (idx, 1)        = 1 ;
BURN_MODE                 (idx, 1)        = 2 ;
BURN_STEP                 (idx, 1)        = 4 ;
BURNUP                    (idx, [1:  2])  = [  1.48859E+01  1.48859E+01 ];
BURN_DAYS                 (idx, 1)        =   3.60000E+02 ;

% Six-factor formula:

SIX_FF_ETA                (idx, [1:   2]) = [  1.49100E+00 0.00041 ];
SIX_FF_KINF               (idx, [1:   2]) = [  1.12902E+00 0.00029 ];

% Criticality eigenvalues:

ANA_KEFF                  (idx, [1:   6]) = [  1.12902E+00 0.00053  1.12275E+00 0.00051  5.47000E-03 0.00873 ];
IMP_KEFF                  (idx, [1:   2]) = [  1.12922E+00 0.00025 ];
COL_KEFF                  (idx, [1:   2]) = [  1.12932E+00 0.00031 ];
ABS_KEFF                  (idx, [1:   2]) = [  1.12922E+00 0.00025 ];
ABS_KINF                  (idx, [1:   2]) = [  1.12922E+00 0.00025 ];
GEOM_ALBEDO               (idx, [1:   6]) = [  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00  1.00000E+00 0.0E+00 ];

% Adjoint weighted time constants using Iterated Fission Probability (IFP):

ADJ_IFP_GEN_TIME          (idx, [1:   6]) = [  2.14000E-05 0.00221  2.14000E-05 0.00222  1.40000E-05 0.03011 ];
ADJ_IFP_IMP_BETA_EFF      (idx, [1:  14]) = [  5.80000E-03 0.01821  2.21E-04 0.1012  1.12E-03 0.0412  1.08E-03 0.0451  3.10E-03 0.0251  1.01E-03 0.0420  4.11E-04 0.0731 ];

% Group constant generation:

GC_UNIVERSE_NAME          (idx, [1:  1])  = '0' ;
MACRO_NG                  (idx, 1)        = 2 ;
MACRO_E                   (idx, [1:   3]) = [  2.00000E+01  6.25000E-07  0.00000E+00 ];
INF_FLX                   (idx, [1:   4]) = [  8.58600E+14 0.00045  3.00080E+14 0.00059 ];
INF_KINF                  (idx, [1:   2]) = [  1.12902E+00 0.00029 ];
INF_TOT                   (idx, [1:   4]) = [  5.38511E-01 0.00012  1.33021E+00 0.00031 ];
INF_ABS                   (idx, [1:   4]) = [  1.01341E-02 0.00071  1.15200E-01 0.00061 ];
INF_NSF                   (idx, [1:   4]) = [  6.88213E-03 0.00091  1.92100E-01 0.00063 ];
