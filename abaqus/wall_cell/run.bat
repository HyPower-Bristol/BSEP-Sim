@echo off
cd /d %~dp0
call abaqus job=max_q_heat interactive
call abaqus job=chamber_heat interactive
call abaqus job=exit_heat interactive
call abaqus job=max_q_stress interactive
call abaqus job=chamber_stress interactive
call abaqus job=exit_stress interactive
call abaqus job=plate_stress interactive
call abaqus python extract.py
echo done: abaqus_results.csv
