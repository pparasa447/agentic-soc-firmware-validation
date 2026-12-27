# Boot, suspend and resume lab guide

Use one ordered event file per cycle. The markers below define this lab’s measurement contract. Adapt them to the target and its instrumentation before drawing conclusions. The analyzer never powers off, reboots or suspends a host.

## Cold start and warm reset

```mermaid
flowchart TD
  A[Cold start] --> B[Power good]
  B --> C[Reset released]
  D[Warm reboot request] --> E[OS shutdown complete]
  E --> F[Warm reset]
  C --> G[Firmware entry]
  F --> G
  G --> H[Memory ready]
  H --> I[Bootloader handoff]
  I --> J[Kernel entry]
  J --> K[Required drivers ready]
  K --> L[Userspace health check]
```

**Cold boot.** Establish the initial power state. Record whether the test starts from mechanical off, soft off or an externally switched rail. A shutdown with standby power present is different from removing all power. Capture the power request, power-good and reset-release edges with an external observer where available. Firmware establishes the execution environment and brings memory online. Training can be full, abbreviated or restored from saved parameters. Record the memory-ready marker before inspecting boot selection, kernel start and OS readiness.

**Warm boot.** Begin with the reboot request from a running OS. Observe service termination and device shutdown, then reset entry and return to firmware. Some domains may remain powered. Firmware can reuse training data, but memory initialization policy is platform-dependent. Record what happened on the DUT. Compare a warm run to a known-good warm run before comparing it with a cold run. A kexec path that bypasses firmware does not fit this contract.

**Debug sequence**

| Symptom | Evidence to compare | Next discriminating test |
|---|---|---|
| Cold start stops before firmware | Power-good, reset release, first console marker | Check external timestamps and console visibility before declaring a hang |
| Cold start stalls near memory readiness | Firmware phase time, memory configuration, training path | Compare the same memory population across builds |
| Warm reset only fails | Last shutdown callback, reset indication, first firmware event | Repeat after a fixed workload and compare device state with a cold start |
| Kernel starts but userspace is slow | Driver probe times, storage readiness, service critical path | Separate a late device from a service waiting on it |
| Missing memory marker | Adjacent markers and instrumentation coverage | Mark the run incomplete and recover the absent trace |

Use a fixed definition of readiness such as a responsive test service plus required devices. A login prompt alone may arrive too early. Record build, BIOS revision, boot mode, storage and peripheral topology with every run.

## Suspend and resume

```mermaid
flowchart TD
  A[Suspend request] --> B[Freeze tasks]
  B --> C[Quiesce devices and configure wake]
  C --> D{Selected mode}
  D -->|s2idle| E[CPU idle loop]
  D -->|deep| F[Platform sleep]
  E --> G[Wake event]
  F --> H[Wake and platform restore]
  G --> I[Resume devices]
  H --> I
  I --> J[Thaw tasks]
  J --> K[Functional health check]
```

1. Record the selected mode, power source, active peripherals, wake configuration, residency counters and a functional baseline.
2. Mark the suspend request. User processes freeze and drivers quiesce I/O. Device management includes prepare, suspend, late and noirq phases. Wake programming can occur during these callbacks. In this schema wake_armed means completion of the test’s readiness checkpoint.
3. In s2idle, CPUs enter the idle loop and hardware may reach low-power platform states. In deep sleep, platform-specific machinery can save context and transition into suspend-to-RAM. Firmware participation varies.
4. Record the first validated wake indication. A timer, power button, lid or device event may be expected. An early interrupt or pending event can abort entry. An entry/exit log pair by itself cannot distinguish all these cases.
5. In the deep profile mark platform restoration before normal device recovery. Drivers restore context through noirq, early, resume and complete phases. Provider and consumer dependencies matter. Some device operations run asynchronously.
6. Verify that tasks thaw and the workload recovers. Check display frame progress, audio, Wi-Fi association and IP traffic, Bluetooth reconnection, USB storage access and Thunderbolt topology as applicable. Define exactly which probes must succeed for health_ok.

### Worked regression

Run the deep baseline against slow-resume.json. Both have 765 ms entry and a 10,000 ms sleep window. Wake to health rises from 1,665 to 4,165 ms. The last interval rises from 666 to 3,166 ms, exceeding the 2,000 ms example budget by 1,166 ms. The measured regression is 2,500 ms. The excess over budget and the regression against baseline answer different questions.

The delay starts after thaw. Inspect resumed application logs, network readiness and the health probe itself. A driver may complete a callback before asynchronous work finishes. Capture the time of the first successful I/O and compare it with the callback end. The example does not identify a failed driver.

### Collecting real evidence

On an authorized Linux lab machine, inspect available data using read-only commands. Skip interfaces unavailable to your account. Keep raw logs private.

```sh
mkdir -p local
cat /sys/power/mem_sleep
journalctl -k -b -o short-monotonic > local/kernel.log
journalctl -k -b -1 -o short-monotonic > local/previous.log
systemd-analyze time
systemd-analyze critical-chain
python -m soc --kernel-log local/kernel.log
```

Create the local directory first. Previous-boot logs require retained journals. systemd timing may omit firmware and loader fields. The log parser pairs Linux PM suspend entry/exit lines, flags unmatched lines and gives source line numbers. It does not infer sleep residency or reconstruct missing firmware stages. For deeper analysis correlate power/suspend_resume, device_pm_callback_start/end, cpu_idle and wakeup source events when captured. Inspect the first error or abort before interpreting the last visible line.

For boot use a continuous external clock across reset, for example timestamped UART and power markers on one lab controller. Within one boot use a suspend-aware clock such as CLOCK_BOOTTIME. Never subtract unrelated kernel uptime timestamps across a reboot. Preserve raw traces separately. Map observed milestones to the exact stage names in examples, set source to lab and omit unobserved stages. Do not fabricate zero-duration intervals.

For repeated tests keep cold, warm, s2idle and deep populations separate. Report sample count, incomplete cycles, failures, median and tail latency by build. Compare like-for-like configurations and inspect outliers before changing budgets.

[Linux sleep states](https://docs.kernel.org/admin-guide/pm/sleep-states.html) · [Linux device callbacks](https://docs.kernel.org/driver-api/pm/devices.html) · [UEFI specifications](https://uefi.org/specifications)
