Offline check of the trap from the command line, 28 December 2026, macOS `sandbox-exec`, only connections to this computer allowed. Wi-Fi itself was on.

- `run_1`, `run_2`: did not finish. The first profile also blocked `/bin/ps`, which the environment code needs. A fault of the check, not of the network.
- `run_3`, `run_4`: second profile, which lets only `/bin/ps` run outside the sandbox. `ps` lists processes and does not use the network.
- `network_check*.txt`: a request to an outside address under each profile, refused.
