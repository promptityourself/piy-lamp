@echo off
rem Runs piy-sops from any folder, with the sops and age versions this project pins.
mise -C "%~dp0.." exec -- python "%~dp0..\piy_sops.py" %*
