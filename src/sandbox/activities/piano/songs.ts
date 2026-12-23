import type { MemoryBridge } from "../../../kernel/memoryBridge";

export interface PianoNoteEvent {
  readonly beat: number;
  readonly midi: number;
  readonly dur: number;
  readonly vel?: number;
}

export interface PianoSong {
  readonly id: string;
  readonly title: string;
  readonly subtitle: string;
  readonly bpm: number;
  readonly lengthBeats: number;
  readonly notes: readonly PianoNoteEvent[];
}

export interface RecordedNote {
  readonly timeMs: number;
  readonly midi: number;
  readonly durMs: number;
  readonly vel: number;
}

export interface PianoRecording {
  readonly id: string;
  readonly title: string;
  readonly createdAt: number;
  readonly durationMs: number;
  readonly notes: readonly RecordedNote[];
}

export interface KeyBinding {
  readonly code: string;
  readonly label: string;
  readonly midi: number; // C4=60 .. C6=84 (25 keys)
  readonly isBlack: boolean;
  readonly jianpu: string;
}

const RECORDINGS_STORAGE_KEY = "piano.recordings";
const MAX_RECORDINGS = 5;

const NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"] as const;
const JIANPU_BASE = ["1", "#1", "2", "#2", "3", "4", "#4", "5", "#5", "6", "#6", "7"] as const;

export const PIANO_KEY_BINDINGS: readonly KeyBinding[] = [
  // Low octave C4..B4 (MIDI 60..71)
  { code: "KeyZ", label: "Z", midi: 60, isBlack: false, jianpu: "1" },
  { code: "KeyS", label: "S", midi: 61, isBlack: true, jianpu: "#1" },
  { code: "KeyX", label: "X", midi: 62, isBlack: false, jianpu: "2" },
  { code: "KeyD", label: "D", midi: 63, isBlack: true, jianpu: "#2" },
  { code: "KeyC", label: "C", midi: 64, isBlack: false, jianpu: "3" },
  { code: "KeyV", label: "V", midi: 65, isBlack: false, jianpu: "4" },
  { code: "KeyG", label: "G", midi: 66, isBlack: true, jianpu: "#4" },
  { code: "KeyB", label: "B", midi: 67, isBlack: false, jianpu: "5" },
  { code: "KeyH", label: "H", midi: 68, isBlack: true, jianpu: "#5" },
  { code: "KeyN", label: "N", midi: 69, isBlack: false, jianpu: "6" },
  { code: "KeyJ", label: "J", midi: 70, isBlack: true, jianpu: "#6" },
  { code: "KeyM", label: "M", midi: 71, isBlack: false, jianpu: "7" },
  // High octave C5..C6 (MIDI 72..84)
  { code: "KeyQ", label: "Q", midi: 72, isBlack: false, jianpu: "1\u0307" },
  { code: "Digit2", label: "2", midi: 73, isBlack: true, jianpu: "#1\u0307" },
  { code: "KeyW", label: "W", midi: 74, isBlack: false, jianpu: "2\u0307" },
  { code: "Digit3", label: "3", midi: 75, isBlack: true, jianpu: "#2\u0307" },
  { code: "KeyE", label: "E", midi: 76, isBlack: false, jianpu: "3\u0307" },
  { code: "KeyR", label: "R", midi: 77, isBlack: false, jianpu: "4\u0307" },
  { code: "Digit5", label: "5", midi: 78, isBlack: true, jianpu: "#4\u0307" },
  { code: "KeyT", label: "T", midi: 79, isBlack: false, jianpu: "5\u0307" },
  { code: "Digit6", label: "6", midi: 80, isBlack: true, jianpu: "#5\u0307" },
  { code: "KeyY", label: "Y", midi: 81, isBlack: false, jianpu: "6\u0307" },
  { code: "Digit7", label: "7", midi: 82, isBlack: true, jianpu: "#6\u0307" },
  { code: "KeyU", label: "U", midi: 83, isBlack: false, jianpu: "7\u0307" },
  { code: "KeyI", label: "I", midi: 84, isBlack: false, jianpu: "1\u0308" },
];

function n(beat: number, midi: number, dur: number, vel = 0.78): PianoNoteEvent {
  return { beat, midi, dur, vel };
}

function twinkleNotes(): PianoNoteEvent[] {
  const melody: PianoNoteEvent[] = [
    // Phrase 1: C C G G A A G-
    n(0, 60, 0.9, 0.8), n(1, 60, 0.9, 0.74), n(2, 67, 0.9, 0.82), n(3, 67, 0.9, 0.76),
    n(4, 69, 0.9, 0.84), n(5, 69, 0.9, 0.78), n(6, 67, 1.8, 0.8),
    // F F E E D D C-
    n(8, 65, 0.9, 0.8), n(9, 65, 0.9, 0.74), n(10, 64, 0.9, 0.8), n(11, 64, 0.9, 0.74),
    n(12, 62, 0.9, 0.78), n(13, 62, 0.9, 0.72), n(14, 60, 1.8, 0.82),
    // Phrase 2: G G F F E E D-
    n(16, 67, 0.9, 0.82), n(17, 67, 0.9, 0.75), n(18, 65, 0.9, 0.78), n(19, 65, 0.9, 0.72),
    n(20, 64, 0.9, 0.78), n(21, 64, 0.9, 0.72), n(22, 62, 1.8, 0.76),
    // Phrase 3: C C G G A A G- / F F E E D D C- (bright upper octave variation)
    n(24, 72, 0.9, 0.84), n(25, 72, 0.9, 0.76), n(26, 79, 0.9, 0.86), n(27, 79, 0.9, 0.8),
    n(28, 77, 0.9, 0.82), n(29, 76, 0.9, 0.8), n(30, 74, 0.9, 0.78), n(31, 72, 2.2, 0.84),
  ];
  const bass: PianoNoteEvent[] = [
    n(0, 48, 1.9, 0.56), n(1, 55, 0.9, 0.44), n(2, 48, 1.9, 0.56), n(3, 55, 0.9, 0.44),
    n(4, 53, 1.9, 0.56), n(5, 57, 0.9, 0.44), n(6, 48, 1.9, 0.56), n(7, 55, 0.9, 0.44),
    n(8, 53, 1.9, 0.56), n(9, 57, 0.9, 0.44), n(10, 48, 1.9, 0.56), n(11, 55, 0.9, 0.44),
    n(12, 43, 1.9, 0.54), n(13, 50, 0.9, 0.42), n(14, 48, 1.9, 0.58), n(15, 52, 0.9, 0.42),
    n(16, 48, 1.9, 0.56), n(17, 55, 0.9, 0.44), n(18, 53, 1.9, 0.54), n(19, 57, 0.9, 0.42),
    n(20, 48, 1.9, 0.54), n(21, 55, 0.9, 0.42), n(22, 43, 1.9, 0.56), n(23, 55, 0.9, 0.44),
    n(24, 48, 1.9, 0.58), n(25, 55, 0.9, 0.46), n(26, 52, 1.9, 0.56), n(27, 55, 0.9, 0.44),
    n(28, 53, 1.9, 0.56), n(29, 48, 0.9, 0.48), n(30, 43, 0.9, 0.5), n(31, 48, 2.6, 0.62),
  ];
  return [...melody, ...bass];
}

function furEliseNotes(): PianoNoteEvent[] {
  const notes: PianoNoteEvent[] = [
    // Opening motif (a minor)
    n(0, 76, 0.45, 0.78), n(0.5, 75, 0.45, 0.72), n(1, 76, 0.45, 0.8), n(1.5, 75, 0.45, 0.72),
    n(2, 76, 0.45, 0.8), n(2.5, 71, 0.45, 0.75), n(3, 74, 0.45, 0.78), n(3.5, 72, 0.45, 0.74),
    n(4, 69, 1.4, 0.82),
    // Left hand Am
    n(4, 45, 1.8, 0.56), n(4.5, 52, 1.3, 0.46), n(5, 57, 1.0, 0.48),
    // Answer 1: C E A B
    n(5.5, 60, 0.45, 0.7), n(6, 64, 0.45, 0.74), n(6.5, 69, 0.45, 0.78), n(7, 71, 1.4, 0.82),
    // Left hand E major
    n(7, 40, 1.8, 0.56), n(7.5, 52, 1.3, 0.45), n(8, 56, 1.0, 0.48),
    // Answer 2: E G# B C
    n(8.5, 64, 0.45, 0.7), n(9, 68, 0.45, 0.74), n(9.5, 71, 0.45, 0.78), n(10, 72, 1.4, 0.82),
    // Left hand Am
    n(10, 45, 1.8, 0.56), n(10.5, 52, 1.3, 0.45), n(11, 57, 1.0, 0.48),
    // Repeat motif
    n(11.5, 64, 0.45, 0.7), n(12, 76, 0.45, 0.8), n(12.5, 75, 0.45, 0.72), n(13, 76, 0.45, 0.8),
    n(13.5, 75, 0.45, 0.72), n(14, 76, 0.45, 0.8), n(14.5, 71, 0.45, 0.74), n(15, 74, 0.45, 0.78),
    n(15.5, 72, 0.45, 0.74), n(16, 69, 1.4, 0.82),
    n(16, 45, 1.8, 0.56), n(16.5, 52, 1.3, 0.46), n(17, 57, 1.0, 0.48),
    // Closing phrase: C E A B / E C B A
    n(17.5, 60, 0.45, 0.7), n(18, 64, 0.45, 0.74), n(18.5, 69, 0.45, 0.78), n(19, 71, 1.4, 0.8),
    n(19, 40, 1.8, 0.56), n(19.5, 52, 1.3, 0.45), n(20, 56, 1.0, 0.48),
    n(20.5, 64, 0.45, 0.72), n(21, 72, 0.45, 0.78), n(21.5, 71, 0.45, 0.76), n(22, 69, 2.8, 0.84),
    n(22, 45, 2.8, 0.58), n(22.5, 52, 2.3, 0.46), n(23, 57, 1.8, 0.48),
    // Gentle coda echo
    n(25, 71, 0.5, 0.72), n(25.5, 72, 0.5, 0.76), n(26, 74, 0.5, 0.8), n(26.5, 76, 1.4, 0.82),
    n(26.5, 48, 2.0, 0.52), n(27, 55, 1.5, 0.42),
    n(28, 72, 0.9, 0.76), n(29, 71, 0.9, 0.72), n(30, 69, 2.4, 0.8), n(30, 45, 2.4, 0.56),
  ];
  return notes;
}

function minuetGNotes(): PianoNoteEvent[] {
  const melody: PianoNoteEvent[] = [
    // Bar 1: D5 G A B C
    n(0, 74, 0.95, 0.82), n(1, 67, 0.48, 0.72), n(1.5, 69, 0.48, 0.74), n(2, 71, 0.48, 0.76), n(2.5, 72, 0.48, 0.78),
    // Bar 2: D5 G G
    n(3, 74, 0.95, 0.82), n(4, 67, 0.95, 0.74), n(5, 67, 0.95, 0.74),
    // Bar 3: E5 C D E F#
    n(6, 76, 0.95, 0.84), n(7, 72, 0.48, 0.74), n(7.5, 74, 0.48, 0.76), n(8, 76, 0.48, 0.78), n(8.5, 78, 0.48, 0.8),
    // Bar 4: G5 G G
    n(9, 79, 0.95, 0.86), n(10, 67, 0.95, 0.74), n(11, 67, 0.95, 0.74),
    // Bar 5: C5 D C B A
    n(12, 72, 0.95, 0.8), n(13, 74, 0.48, 0.76), n(13.5, 72, 0.48, 0.74), n(14, 71, 0.48, 0.72), n(14.5, 69, 0.48, 0.72),
    // Bar 6: B4 C B A G
    n(15, 71, 0.95, 0.8), n(16, 72, 0.48, 0.76), n(16.5, 71, 0.48, 0.74), n(17, 69, 0.48, 0.72), n(17.5, 67, 0.48, 0.72),
    // Bar 7: F#4 G A B G
    n(18, 66, 0.95, 0.76), n(19, 67, 0.48, 0.74), n(19.5, 69, 0.48, 0.76), n(20, 71, 0.48, 0.78), n(20.5, 67, 0.48, 0.74),
    // Bar 8: A4 -
    n(21, 69, 2.7, 0.8),
    // Bar 9-12 cadence back to G
    n(24, 74, 0.95, 0.82), n(25, 67, 0.48, 0.72), n(25.5, 69, 0.48, 0.74), n(26, 71, 0.48, 0.76), n(26.5, 72, 0.48, 0.78),
    n(27, 74, 0.95, 0.82), n(28, 72, 0.95, 0.78), n(29, 71, 0.95, 0.76),
    n(30, 69, 0.95, 0.76), n(31, 67, 0.95, 0.74), n(32, 66, 0.95, 0.74),
    n(33, 67, 2.8, 0.84),
  ];
  const bass: PianoNoteEvent[] = [
    n(0, 43, 2.0, 0.56), n(2, 50, 0.9, 0.46),
    n(3, 47, 2.8, 0.54),
    n(6, 48, 2.8, 0.56),
    n(9, 47, 2.8, 0.54),
    n(12, 45, 2.8, 0.54),
    n(15, 43, 2.8, 0.54),
    n(18, 50, 2.0, 0.52), n(20, 43, 0.9, 0.46),
    n(21, 50, 2.7, 0.56),
    n(24, 43, 2.0, 0.56), n(26, 50, 0.9, 0.46),
    n(27, 47, 1.9, 0.54), n(29, 48, 0.9, 0.48),
    n(30, 50, 2.0, 0.54), n(32, 50, 0.9, 0.48),
    n(33, 43, 2.8, 0.6), n(33, 55, 2.8, 0.44),
  ];
  return [...melody, ...bass];
}

function jasmineNotes(): PianoNoteEvent[] {
  const melody: PianoNoteEvent[] = [
    // 好一朵美丽的茉莉花
    n(0, 64, 0.9, 0.76), n(1, 64, 0.48, 0.72), n(1.5, 67, 0.48, 0.76), n(2, 69, 0.48, 0.8),
    n(2.5, 72, 0.48, 0.84), n(3, 72, 0.48, 0.82), n(3.5, 69, 0.48, 0.78),
    n(4, 67, 1.4, 0.8), n(5.5, 67, 0.48, 0.72), n(6, 69, 0.9, 0.78), n(7, 67, 0.9, 0.74),
    // 好一朵美丽的茉莉花 (repeat phrase)
    n(8, 64, 0.9, 0.76), n(9, 64, 0.48, 0.72), n(9.5, 67, 0.48, 0.76), n(10, 69, 0.48, 0.8),
    n(10.5, 72, 0.48, 0.84), n(11, 72, 0.48, 0.82), n(11.5, 69, 0.48, 0.78),
    n(12, 67, 1.4, 0.8), n(13.5, 67, 0.48, 0.72), n(14, 69, 0.9, 0.78), n(15, 67, 0.9, 0.74),
    // 芬芳美丽满枝桠
    n(16, 67, 0.9, 0.78), n(17, 67, 0.9, 0.74), n(18, 67, 0.48, 0.76), n(18.5, 64, 0.48, 0.72),
    n(19, 67, 0.9, 0.8), n(20, 69, 0.9, 0.82), n(21, 69, 0.9, 0.78), n(22, 67, 1.8, 0.8),
    // 又香又白人人夸
    n(24, 64, 0.9, 0.78), n(25, 62, 0.48, 0.74), n(25.5, 64, 0.48, 0.76), n(26, 67, 0.9, 0.8),
    n(27, 64, 0.48, 0.74), n(27.5, 62, 0.48, 0.72), n(28, 60, 1.4, 0.82),
    n(29.5, 62, 0.48, 0.72), n(30, 60, 2.2, 0.84),
  ];
  const bass: PianoNoteEvent[] = [
    n(0, 48, 1.8, 0.5), n(2, 55, 1.8, 0.44), n(4, 48, 1.8, 0.5), n(6, 52, 1.8, 0.42),
    n(8, 48, 1.8, 0.5), n(10, 57, 1.8, 0.44), n(12, 55, 1.8, 0.48), n(14, 52, 1.8, 0.42),
    n(16, 48, 1.8, 0.5), n(18, 55, 1.8, 0.44), n(20, 45, 1.8, 0.5), n(22, 52, 1.8, 0.44),
    n(24, 48, 1.8, 0.5), n(26, 55, 1.8, 0.44), n(28, 43, 1.8, 0.48), n(30, 48, 2.4, 0.56),
  ];
  return [...melody, ...bass];
}

function farewellNotes(): PianoNoteEvent[] {
  const melody: PianoNoteEvent[] = [
    // 长亭外，古道边
    n(0, 67, 1.4, 0.78), n(1.5, 64, 0.48, 0.72), n(2, 67, 0.9, 0.78), n(3, 72, 1.8, 0.84),
    n(5, 69, 0.9, 0.78), n(6, 72, 0.9, 0.8), n(7, 67, 1.8, 0.76),
    // 芳草碧连天
    n(9, 67, 1.4, 0.78), n(10.5, 60, 0.48, 0.7), n(11, 62, 0.48, 0.72), n(11.5, 64, 0.9, 0.78),
    n(12.5, 62, 0.48, 0.74), n(13, 60, 0.48, 0.72), n(13.5, 62, 2.3, 0.76),
    // 晚风拂柳笛声残
    n(16, 67, 1.4, 0.78), n(17.5, 64, 0.48, 0.72), n(18, 67, 0.9, 0.78), n(19, 72, 1.8, 0.84),
    n(21, 71, 0.9, 0.8), n(22, 69, 0.9, 0.78), n(23, 67, 1.8, 0.76),
    // 夕阳山外山
    n(25, 69, 1.4, 0.8), n(26.5, 67, 0.48, 0.74), n(27, 64, 0.9, 0.76),
    n(28, 62, 0.9, 0.74), n(29, 60, 2.8, 0.84),
  ];
  const bass: PianoNoteEvent[] = [
    n(0, 48, 1.9, 0.52), n(1, 55, 0.9, 0.4), n(2, 52, 1.9, 0.46), n(3, 48, 1.9, 0.52),
    n(5, 53, 1.9, 0.52), n(6, 57, 0.9, 0.42), n(7, 48, 1.9, 0.52), n(8, 55, 0.9, 0.4),
    n(9, 48, 1.9, 0.52), n(11, 52, 1.9, 0.46), n(13.5, 43, 2.4, 0.52), n(14.5, 50, 1.4, 0.42),
    n(16, 48, 1.9, 0.52), n(18, 52, 1.9, 0.46), n(19, 48, 1.9, 0.52), n(21, 53, 1.9, 0.52),
    n(23, 48, 1.9, 0.52), n(25, 53, 1.9, 0.52), n(27, 48, 1.0, 0.48), n(28, 43, 1.0, 0.48),
    n(29, 48, 3.0, 0.58), n(29, 55, 3.0, 0.42),
  ];
  return [...melody, ...bass];
}

function canonDNotes(): PianoNoteEvent[] {
  // Classic Pachelbel progression: D A Bm F#m G D G A (each 4 beats)
  const chords: readonly (readonly [number, number, number])[] = [
    [50, 57, 62], // D
    [45, 52, 57], // A
    [47, 54, 59], // Bm
    [42, 49, 54], // F#m
    [43, 50, 55], // G
    [50, 57, 62], // D
    [43, 50, 55], // G
    [45, 52, 57], // A
  ];
  const notes: PianoNoteEvent[] = [];
  chords.forEach(([r, f, t], i) => {
    const b = i * 4;
    notes.push(
      n(b + 0, r, 1.8, 0.58),
      n(b + 1, f, 1.0, 0.46),
      n(b + 2, t, 1.0, 0.48),
      n(b + 3, f, 0.9, 0.44),
    );
  });
  // Melody phrase 1 (whole notes -> flowing half/quarter notes)
  const melody: PianoNoteEvent[] = [
    n(0, 78, 3.6, 0.8),
    n(4, 76, 3.6, 0.78),
    n(8, 74, 3.6, 0.78),
    n(12, 73, 3.6, 0.76),
    n(16, 71, 1.9, 0.76), n(18, 74, 1.9, 0.8),
    n(20, 69, 1.9, 0.76), n(22, 73, 1.9, 0.78),
    n(24, 71, 1.0, 0.76), n(25, 74, 1.0, 0.8), n(26, 79, 1.0, 0.84), n(27, 78, 1.0, 0.82),
    n(28, 76, 1.9, 0.8), n(30, 74, 1.0, 0.78), n(31, 73, 1.4, 0.78),
    // Extra shimmering high line
    n(16, 79, 0.9, 0.64), n(17, 78, 0.9, 0.62), n(20, 76, 0.9, 0.64), n(21, 74, 0.9, 0.62),
    n(28, 81, 1.5, 0.66), n(30, 76, 1.8, 0.62),
  ];
  return [...notes, ...melody];
}

function lumingNotes(): PianoNoteEvent[] {
  // Original bright pentatonic morning campus theme (C major / G pentatonic feel)
  const melody: PianoNoteEvent[] = [
    // Opening sunrise shimmer
    n(0, 72, 0.95, 0.78), n(1, 74, 0.95, 0.76), n(2, 76, 0.95, 0.82), n(3, 79, 0.95, 0.84),
    n(4, 81, 1.4, 0.86), n(5.5, 79, 0.48, 0.76), n(6, 76, 1.8, 0.8),
    n(8, 74, 0.95, 0.78), n(9, 76, 0.48, 0.74), n(9.5, 74, 0.48, 0.72), n(10, 72, 1.8, 0.8),
    n(12, 69, 0.95, 0.74), n(13, 72, 0.95, 0.78), n(14, 74, 1.9, 0.82),
    // Second section: lake breeze arpeggio melody
    n(16, 76, 0.48, 0.78), n(16.5, 79, 0.48, 0.8), n(17, 81, 0.95, 0.84), n(18, 84, 1.8, 0.88),
    n(20, 81, 0.95, 0.82), n(21, 79, 0.48, 0.78), n(21.5, 76, 0.48, 0.76), n(22, 74, 1.8, 0.8),
    n(24, 72, 0.95, 0.78), n(25, 74, 0.48, 0.74), n(25.5, 76, 0.48, 0.78), n(26, 79, 1.4, 0.84),
    n(27.5, 76, 0.48, 0.76), n(28, 74, 0.95, 0.78), n(29, 72, 2.8, 0.84),
  ];
  const bass: PianoNoteEvent[] = [
    n(0, 48, 1.9, 0.52), n(1, 55, 0.9, 0.42), n(2, 52, 1.9, 0.48), n(3, 55, 0.9, 0.42),
    n(4, 53, 1.9, 0.52), n(5, 57, 0.9, 0.42), n(6, 48, 1.9, 0.52), n(7, 55, 0.9, 0.42),
    n(8, 43, 1.9, 0.5), n(9, 50, 0.9, 0.4), n(10, 48, 1.9, 0.52), n(11, 55, 0.9, 0.42),
    n(12, 45, 1.9, 0.5), n(13, 52, 0.9, 0.4), n(14, 43, 1.9, 0.52), n(15, 50, 0.9, 0.42),
    n(16, 48, 1.9, 0.54), n(17, 55, 0.9, 0.44), n(18, 53, 1.9, 0.54), n(19, 60, 0.9, 0.44),
    n(20, 45, 1.9, 0.52), n(21, 52, 0.9, 0.42), n(22, 43, 1.9, 0.52), n(23, 50, 0.9, 0.42),
    n(24, 48, 1.9, 0.52), n(25, 55, 0.9, 0.42), n(26, 52, 1.9, 0.5), n(27, 55, 0.9, 0.42),
    n(28, 43, 1.0, 0.48), n(29, 48, 2.9, 0.58), n(29, 55, 2.9, 0.44),
  ];
  return [...melody, ...bass];
}

export const BUILTIN_PIANO_SONGS: readonly PianoSong[] = [
  {
    id: "twinkle",
    title: "小星星变奏",
    subtitle: "莫扎特主题 · C 大调",
    bpm: 108,
    lengthBeats: 34,
    notes: twinkleNotes(),
  },
  {
    id: "fur_elise",
    title: "致爱丽丝",
    subtitle: "贝多芬 · a 小调经典片段",
    bpm: 120,
    lengthBeats: 33,
    notes: furEliseNotes(),
  },
  {
    id: "minuet_g",
    title: "G 大调小步舞曲",
    subtitle: "巴赫 / 佩措尔德",
    bpm: 112,
    lengthBeats: 36,
    notes: minuetGNotes(),
  },
  {
    id: "jasmine",
    title: "茉莉花",
    subtitle: "江南民歌 · 五声织体伴奏",
    bpm: 88,
    lengthBeats: 33,
    notes: jasmineNotes(),
  },
  {
    id: "farewell",
    title: "送别",
    subtitle: "长亭外古道边 · 校园经典",
    bpm: 84,
    lengthBeats: 32,
    notes: farewellNotes(),
  },
  {
    id: "canon_d",
    title: "D 大调卡农",
    subtitle: "帕赫贝尔 · 经典和弦分解与旋律",
    bpm: 82,
    lengthBeats: 33,
    notes: canonDNotes(),
  },
  {
    id: "luming",
    title: "鹿鸣·校园晨曲",
    subtitle: "麓山梅溪湖原创明朗五声钢琴小品",
    bpm: 98,
    lengthBeats: 32,
    notes: lumingNotes(),
  },
];

export function midiToNoteName(midi: number): string {
  const m = Math.max(0, Math.min(127, Math.round(midi)));
  const pc = m % 12;
  const octave = Math.floor(m / 12) - 1;
  return `${NOTE_NAMES[pc]}${octave}`;
}

export function midiToJianpu(midi: number): string {
  const m = Math.max(0, Math.min(127, Math.round(midi)));
  const pc = m % 12;
  const octaveDiff = Math.floor(m / 12) - 5; // C4 (60) -> 0
  const base = JIANPU_BASE[pc];
  if (octaveDiff === 0) return base;
  if (octaveDiff === 1) return `${base}\u0307`;
  if (octaveDiff === 2) return `${base}\u0308`;
  if (octaveDiff > 2) return `${base}^${octaveDiff}`;
  if (octaveDiff === -1) return `${base}\u0323`;
  if (octaveDiff === -2) return `${base}\u0324`;
  return `${base}_${Math.abs(octaveDiff)}`;
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function sanitizeRecordedNote(raw: unknown): RecordedNote | null {
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  if (
    !isFiniteNumber(obj.timeMs) ||
    !isFiniteNumber(obj.midi) ||
    !isFiniteNumber(obj.durMs) ||
    !isFiniteNumber(obj.vel)
  ) {
    return null;
  }
  return {
    timeMs: Math.max(0, obj.timeMs),
    midi: Math.max(21, Math.min(108, Math.round(obj.midi))),
    durMs: Math.max(40, obj.durMs),
    vel: Math.max(0.05, Math.min(1, obj.vel)),
  };
}

function sanitizeRecording(raw: unknown): PianoRecording | null {
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  if (
    typeof obj.id !== "string" ||
    obj.id.length === 0 ||
    typeof obj.title !== "string" ||
    !isFiniteNumber(obj.createdAt) ||
    !isFiniteNumber(obj.durationMs) ||
    !Array.isArray(obj.notes)
  ) {
    return null;
  }
  const notes: RecordedNote[] = [];
  for (const item of obj.notes) {
    const clean = sanitizeRecordedNote(item);
    if (clean) notes.push(clean);
  }
  if (notes.length === 0) return null;
  return {
    id: obj.id,
    title: obj.title.slice(0, 60) || "未命名录音",
    createdAt: obj.createdAt,
    durationMs: Math.max(500, obj.durationMs),
    notes,
  };
}

export function loadPianoRecordings(memory: MemoryBridge): PianoRecording[] {
  const raw = memory.get<unknown>(RECORDINGS_STORAGE_KEY, []);
  if (!Array.isArray(raw)) return [];
  const valid: PianoRecording[] = [];
  for (const item of raw) {
    const rec = sanitizeRecording(item);
    if (rec) valid.push(rec);
  }
  return valid.sort((a, b) => b.createdAt - a.createdAt).slice(0, MAX_RECORDINGS);
}

export function savePianoRecording(memory: MemoryBridge, rec: PianoRecording): PianoRecording[] {
  const clean = sanitizeRecording(rec);
  const existing = loadPianoRecordings(memory);
  if (!clean) return existing;
  const next = [clean, ...existing.filter((item) => item.id !== clean.id)]
    .sort((a, b) => b.createdAt - a.createdAt)
    .slice(0, MAX_RECORDINGS);
  memory.set(RECORDINGS_STORAGE_KEY, next);
  return next;
}

export function deletePianoRecording(memory: MemoryBridge, id: string): PianoRecording[] {
  const next = loadPianoRecordings(memory).filter((item) => item.id !== id);
  memory.set(RECORDINGS_STORAGE_KEY, next);
  return next;
}
