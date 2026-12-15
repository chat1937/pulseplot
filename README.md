# PulsePlot

PulsePlot is an offline host tool for finding long gaps between events recorded by QNX 8.0 applications. It takes a text export from `slog2info -f -S` and produces a local HTML chart and machine-readable JSON. A developer can follow the peak interval back to two input lines without publishing the message bodies. The report retains process names, process IDs and buffer names. Keep real reports private.

## Run the host demo

Use Python 3.10 or later in this directory. No packages, web service, or account are required.

```powershell
python -I pulseplot.py synthetic.log --budget-ms 25 --html demo.html --synthetic
python -I test_pulseplot.py
```

Open [demo.html](demo.html). The fixture interleaves two process IDs across a second boundary. Twelve events produce ten valid intervals. Lines 5 and 9 belong to the same process, buffer, and event code. Their 60 ms gap is the only one above 25 ms. The other process peaks at 21 ms. Compare [the expected JSON](demo.json) with the output of the first command.

Each stream groups a buffer set including its PID, a buffer name and a numeric code. The parser uses integer milliseconds and keeps capture order. A backwards timestamp or a new oldest-packet marker starts a separate interval sequence. P95 uses the nearest rank. The report plots up to 60 recent gaps per stream and retains statistics for the full capture. A gap can reflect logging loss, clock changes or application behavior. It cannot by itself establish a scheduler deadline miss.

Use a single buffer set for focused analysis and captures below 150,000 lines. Use ordinary process and buffer names with letters, numbers, dots, underscores or hyphens. Omit color and thread-ID flags. Check the skipped-line count before interpreting results. A missing valid stream causes a nonzero exit.

## Check continuity across event codes

The [QNX 8.0 export format](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slog2info.html) marks the oldest packet in a buffer with `*`. PulsePlot conservatively starts a new segment for every code in that process and buffer when the marker appears or its clock moves backwards. A break counts one discarded pair of successive events in a stream, even if several segment changes occur between them. An initial marker alone counts zero breaks.

Try these four synthetic rows at a budget of 25 ms.

```text
10.000 app.123 ticks  71 SLOG2_INFO a
10.020 app.123 ticks* 72 SLOG2_INFO b
10.060 app.123 ticks  71 SLOG2_INFO c
10.080 app.123 ticks  71 SLOG2_INFO d
```

Code 71 crosses the boundary at line 2. Its only valid interval is 20 ms between lines 3 and 4. Remove the asterisk and the 60 ms gap between lines 1 and 3 is also valid and over budget. A marker from another PID or buffer leaves this stream intact. This policy depends on visible boundaries. Analyze independent exports separately if their boundaries are missing.

Run `python -I test_pulseplot.py BufferBoundaryTests` to exercise these cases.

## Optional QNX probe and pending target verification

The following recipe targets **QNX SDP 8.0**, x86-64 in QEMU, using the QNX `qcc` compiler and `libslog2`. This recipe is pending validation. The bundled log is synthetic. Only the Windows analysis tool has been tested. The C probe has not been compiled or run in a QNX target environment.

1. In a configured QNX SDP 8.0 development shell, build the optional sample.

   ```sh
   qcc -Vgcc_ntox86_64 -o pulseprobe pulseprobe.c -lslog2
   ```

2. Transfer the executable to a compatible QNX 8.0 test environment with `slogger2` already running. The sample emits 40 numbered events with two longer requested waits. Actual intervals may vary. Export only its own buffer set.

   ```sh
   ./pulseprobe
   slog2info -f -S -b pulseprobe > pulseprobe.log
   ```

3. Copy the text file back to the host and run the analyzer. Confirm that the expected event codes, counts and longer intervals correspond to the probe. Keep the compiler version, build output and observed results separately from the fixture.

   ```powershell
   python -I pulseplot.py pulseprobe.log --budget-ms 25 --html observed.html
   ```

The format and API references are [slog2info](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/s/slog2info.html), [slog2_register](https://qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/slog2_register.html), [slog2f](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.lib_ref/topic/s/slog2f.html) and [qcc](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/q/qcc.html).

## AI assistance

AI assisted with the code, synthetic test data, documentation and project description.
The English demonstration uses a synthesized voice.
