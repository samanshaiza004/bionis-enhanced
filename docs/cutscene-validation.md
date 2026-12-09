# Cinematic validation

## Acceptance criterion

Correct cinematic playback is the acceptance criterion, not an arbitrary FPS
counter. A 30 FPS prerecorded movie presented twice per source frame can be
correct; an in-engine cinematic rendered at 60 FPS can also be correct.

## Measurements

| Measurement | Establishes |
|---|---|
| Presentation FPS | How often frames are presented |
| Unique rendered frames | Whether presentation has new visual information |
| Simulation delta | How quickly game time advances |
| Cinematic duration | Whether the event runs at intended speed |
| Audio sync | Whether sound and visuals stay aligned |

## Reference

Use **stock XCDE at 30 FPS** as the behavioural reference. Compare:

- cinematic duration from first frame to last
- dialogue/subtitle timing
- character and camera animation speed
- music/SFX alignment
- skip/advance behavior
- event-viewer playback

## Test paths

1. Opening pre-rendered movie
2. In-engine story event
3. Event viewer replay
4. Gameplay-to-cutscene and cutscene-to-gameplay transitions
5. Pause, skip and resume behavior

## Current observation

The opening cinematic was observed at 60 FPS presentation. That is not
automatically a defect. The movie/event path still needs the measurements above
before claiming pass or fail.

## Timing distinction

The runtime's 30 FPS movie/event policy changes the **simulation delta**. The
VSync hook separately requests **engine interval 1**. Presentation rate alone
does not prove the cinematic is running at the intended speed.
