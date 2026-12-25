# JDK Flight Recorder (JFR)

Use a short **profile** recording to investigate a problem you can reproduce.
For intermittent problems, keep a **default** recording running and save the
last few minutes when the problem occurs. The default configuration collects
less detail and typically has lower overhead.

JFR has been part of OpenJDK since [JDK 11](https://openjdk.org/jeps/328).
On modern HotSpot JVMs, start recording directly. You can omit the old Oracle
JDK 8 flags `-XX:+UnlockCommercialFeatures` and `-XX:+FlightRecorder`.
For legacy deployments, check your vendor's [OpenJDK 8 backport](https://developers.redhat.com/blog/2020/08/25/get-started-with-jdk-flight-recorder-in-openjdk-8u/).

These shell examples target JDK 21 and 25. Use the full JDK matching the
application. A `.jfc` file controls which events to collect. A `.jfr` file
contains the recorded events.

## Record application startup

Put the JVM option before `-jar`. Replace `app.jar` with your application.

```sh
java -XX:StartFlightRecording=name=startup,settings=profile,duration=20s,filename=startup.jfr -jar app.jar
```

The JVM writes `startup.jfr` in its working directory after 20 seconds and
continues running. To skip the first five seconds, add `,delay=5s` to the
recording option.

## Record a running JVM

Run `jcmd` on the same host under the application's user and group. In a
container, run it inside the application container if possible. Choose the
application PID from the list and use a directory writable by the target JVM.
The examples assume both processes can access the same paths.

```sh
jcmd -l
pid=12345  # Replace with the application PID
jcmd "$pid" help JFR.start
```

### Capture a short profile

Start this just before reproducing the problem. Wait for the recording to
finish before opening the file.

```sh
jcmd "$pid" JFR.start name=profile settings=profile duration=30s filename="$PWD/profile.jfr"
jcmd "$pid" JFR.check
```

### Keep a rolling history

Limit both age and disk usage. Older chunks are discarded as either limit
is reached, so a busy JVM may retain less than an hour.

```sh
jcmd "$pid" JFR.start name=baseline settings=default disk=true maxage=1h maxsize=256m
```

After an incident, save up to the last five minutes. The recording continues
after the dump. Choose a fresh filename for each snapshot.

```sh
jcmd "$pid" JFR.dump name=baseline maxage=5m filename="$PWD/incident.jfr"
```

When finished, stop the recording. Dump first to keep any data you need.

```sh
jcmd "$pid" JFR.stop name=baseline
```

## Investigate allocations and memory

Create a custom configuration from the bundled profile without editing
`$JAVA_HOME/lib/jfr/profile.jfc`. This increases allocation sampling and
records physical memory every 15 seconds.

```sh
jfr configure --input profile.jfc allocation-profiling=high \
  'jdk.PhysicalMemory#period=15s' --output custom.jfc
jcmd "$pid" JFR.start name=detail settings="$PWD/custom.jfc" duration=20s filename="$PWD/detail.jfr"
```

After the recording finishes, identify classes that account for the most
estimated allocation volume and inspect the memory readings.

```sh
jfr view allocation-by-class detail.jfr
jfr print --events jdk.PhysicalMemory detail.jfr
```

`jdk.ObjectAllocationSample` uses weighted samples. A class can account for
heavy allocation even when its objects are short-lived. To investigate heap
retention, also check heap usage after garbage collection. Physical memory
describes the machine, not the Java heap.

## Inspect a recording

Start with event counts and duration. Then look at frequently sampled methods
and individual garbage collections. The `jfr view` command requires JDK 21
or later.

```sh
jfr summary startup.jfr
jfr view hot-methods startup.jfr
jfr print --events jdk.GarbageCollection startup.jfr
```

For an interactive timeline, open the recording in
[JDK Mission Control](https://openjdk.org/projects/jmc/). To compare events
with UTC application logs, launch Mission Control with
`jmc -vmargs -Duser.timezone=UTC`.

## Measure CPU time on Linux with JDK 25

JDK 25 introduced experimental [CPU-time profiling](https://openjdk.org/jeps/509)
on Linux. Use this when you want samples based on CPU time consumed by each
thread. Enable the event explicitly and wait for the ten-second recording to
finish before running the view.

```sh
jcmd "$pid" JFR.start name=cpu settings=profile duration=10s \
  'jdk.CPUTimeSample#enabled=true' 'jdk.CPUTimeSample#throttle=10ms' \
  filename="$PWD/cpu.jfr"
```

```sh
jfr view cpu-time-hot-methods cpu.jfr
```

## Before sharing a recording

Recordings can expose environment variables, JVM arguments and system
properties. On JDK 21 or later, create a filtered copy and review it before
sharing.

```sh
jfr scrub --exclude-events jdk.InitialSystemProperty,jdk.InitialEnvironmentVariable,jdk.SystemProcess,jdk.JVMInformation \
  startup.jfr filtered.jfr
jfr summary filtered.jfr
```

This removes only the listed events. Other events can still contain sensitive
data, including file paths, hostnames and application-specific messages.

## Command references

- [Java launcher and startup options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [jcmd recording commands](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [jfr configuration and analysis](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html)
