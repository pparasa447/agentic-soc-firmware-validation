# Power management from workload to silicon

This guide follows a Linux laptop SoC. The P-unit here is a conceptual platform power controller. Actual interfaces, firmware responsibilities, rail sharing and sleep support vary by SoC. The project models visible behavior using public concepts. It contains no vendor register maps or firmware images.

## 1. Who controls what?

```mermaid
flowchart TD
  A[Workload and interrupts] --> B[Linux scheduler]
  B --> C[CPUFreq or intel_pstate]
  B --> D[CPUIdle governor and driver]
  C --> E[Performance requests or HWP bounds]
  D --> F[Core idle requests]
  E --> G[Hardware and firmware power controller]
  F --> G
  H[Temperature, current and package limits] --> G
  G --> I[Voltage regulators and clock control]
  G --> J[Core, graphics and shared domains]
  K[Device runtime PM and wake sources] --> L[Platform sleep coordinator]
  L <--> G
  J --> M[Frequency, energy and residency counters]
  M --> B
```

| Layer | Decision | Useful evidence |
|---|---|---|
| Applications and scheduler | Runnable work, CPU placement, latency demand | Workload progress, scheduler trace and utilization |
| CPU performance driver | Frequency target or permitted performance range and preference | CPUFreq policy, governor, min/max, energy preference |
| Hardware or P-unit firmware | Arbitrate demand against package budget, thermal headroom, shared rails and other domains | Effective clock, energy, thermal sensors and limit indicators when exposed |
| Voltage and clock control | Apply a safe operating point and wait for hardware readiness | Board telemetry, approved firmware events and measured performance |
| CPUIdle and platform PM | Select idle depth and coordinate package/device dependencies | Idle transitions, residency deltas, interrupts and active device constraints |
| Device drivers and ACPI | Quiesce devices, preserve context, configure wake and recover | Driver callbacks, wake events, bus enumeration and functional tests |

The arrows represent dependencies. An OS request need not be a synchronous firmware mailbox exchange. With Intel Hardware-managed P-states (HWP), hardware can select performance autonomously within OS-provided constraints. A software-visible request completing does not guarantee that a core has reached a particular clock.

## 2. Walk through a DVFS request

1. Start a fixed workload and mark the beginning of useful work. Record CPU affinity, policy, power source, ambient conditions and baseline temperature.
2. More tasks become runnable. A governor or performance driver updates the target or limits. With HWP, hardware can respond within existing bounds before the OS changes them.
3. The controller considers the request alongside thermal margin, available current, package power and CPU/GPU competition. A maximum setting is an allowed bound, not a guaranteed frequency.
4. For an upward transition that requires more voltage, a typical controller establishes sufficient voltage before increasing clock speed. On a downward transition it can reduce the clock first. Shared rails, intermediate points and regulator feedback can change the sequence.
5. Compare demand, effective execution frequency and useful work over the same interval. The CPUFreq scaling_cur_freq value can reflect a requested state. Use supported effective-frequency counters or turbostat when available.
6. Reduce load and verify recovery. A lower clock under a power cap can be expected. A persistent drop after cooling and removing the cap warrants a separate reproduction.

**Model check.** The example changes demand at 500 ms. Frequency can move by 800 MHz per 100 ms step. An unmet request greater than 200 MHz for 300 ms outside the hot region triggers a finding. In the stuck trace row 9 is the first violation. When temperature reaches 90 °C the model caps frequency at 1600 MHz and allows 200 ms to settle. The hot example tests successful protection. The cooling-fault example intentionally ignores the cap. These numbers are test settings, never product specifications.

## 3. P-states, C-states and low-power residency

- P-states describe active performance choices. C0 means executing or available for execution. Idle states trade entry and exit cost against the energy saved while waiting.
- The idle governor estimates time until the next event and considers exit latency constraints. An interrupt, polling loop or timer can prevent long idle intervals even with low average CPU utilization.
- A core can be idle while a package remains active. Other cores, a graphics workload, memory activity or a device holding a shared resource can block a deeper package state.
- Runtime PM can suspend an individual device while the system continues working. A PCIe link power state, a device D-state and a CPU C-state describe different objects. Check the device and its upstream dependencies.
- S0ix refers to low-power platform substates while in S0 on supported designs. Linux s2idle describes an OS suspend path. Entering that path alone does not prove S0ix residency. A deep system sleep path can use ACPI S3 where supported.

**Measurement worksheet**

| Quantity | Calculation | Common error |
|---|---|---|
| Average package power | Energy change in microjoules / 1,000,000 / elapsed seconds | Treating an energy counter as instantaneous watts |
| Idle residency | State time delta / elapsed time in matching units | Adding per-core percentages and treating the total as package residency |
| S0ix window percentage | 100 × S0ix delta in microseconds / elapsed microseconds including sleep | Using a clock that stops during suspend |
| Energy per completed task | Energy change in joules / completed operations | Comparing unequal workloads by average power alone |

The sampler handles one known-range RAPL counter wrap. A reset can look like a wrap. Repeat short samples in the same boot, reject discontinuities and check which domain intel-rapl:0 represents. A package counter cannot measure the whole board. Use a calibrated rail or wall-power instrument for physical energy attribution.

## 4. Worked diagnosis

**Low performance with high demand.** Verify completed work first. If demand is high but the requested limit is low, review OS policy, workload placement and power mode. If the request is high and delivered frequency is low, inspect temperature, package energy and competing graphics activity. Repeat with one variable changed. Firmware is one candidate among several.

**Low S0ix percentage.** Establish whether the cycle reached s2idle, then compare the counter delta against the entire measurement window. Check frequent wake events, runtime-active devices, external displays and USB or PCIe dependencies. Repeat with a known-good device configuration. A zero delta from a missing counter is invalid evidence.

**High idle power with deep CPU idle.** Compare CPU and package residency with board power. Look for display refresh, storage, network traffic or a powered peripheral. Match the current peaks to interrupt activity and device logs before assigning a cause.

## Public references

[Linux CPUFreq](https://docs.kernel.org/admin-guide/pm/cpufreq.html) · [Intel P-state driver](https://docs.kernel.org/admin-guide/pm/intel_pstate.html) · [CPUIdle](https://docs.kernel.org/admin-guide/pm/cpuidle.html) · [Power capping and RAPL](https://docs.kernel.org/power/powercap/powercap.html) · [Device PM](https://docs.kernel.org/driver-api/pm/devices.html) · [System sleep states](https://docs.kernel.org/admin-guide/pm/sleep-states.html)
