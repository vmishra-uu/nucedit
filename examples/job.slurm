#!/bin/bash
#SBATCH -J serpent_job
#SBATCH -N 1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=32
#SBATCH -t 24:00:00
#SBATCH -o %x_%j.out

export OMP_NUM_THREADS=$SLURM_CPUS_PER_TASK
sss2 -omp $SLURM_CPUS_PER_TASK input
