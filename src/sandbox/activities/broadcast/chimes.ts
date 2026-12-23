import type { PianoNoteEvent, PianoSong } from "../piano/songs";

export interface BroadcastPresetMessage {
  readonly id: string;
  readonly label: string;
  readonly text: string;
}

export interface BroadcastVoiceClip {
  readonly id: string;
  readonly title: string;
  readonly subtitle: string;
  readonly url: string;
  readonly marqueeText: string;
}

/** Lazy-loaded MiniMax speech-2.8-hd Chinese campus radio announcements (0 cold-start requests). */
export const BROADCAST_VOICE_CLIPS: readonly BroadcastVoiceClip[] = [
  {
    id: "voice_welcome",
    title: "欢迎播报 · 校园之声",
    subtitle: "MiniMax 真人校园广播播音",
    url: "./audio/broadcast/welcome.mp3",
    marqueeText: "麓山梅溪湖实验中学 · 校园之声广播站 欢迎漫游校园",
  },
  {
    id: "voice_break",
    title: "阳光大课间广播",
    subtitle: "MiniMax 真人校园广播播音",
    url: "./audio/broadcast/break_time.mp3",
    marqueeText: "阳光大课间时间到了，请同学们有序前往田径场与篮球场活动",
  },
  {
    id: "voice_evening",
    title: "晚风放学播报",
    subtitle: "MiniMax 真人校园广播播音",
    url: "./audio/broadcast/evening.mp3",
    marqueeText: "晚风轻拂麓山红砖，祝同学们放学平安、明天见",
  },
];

function n(beat: number, midi: number, dur: number, vel = 0.8): PianoNoteEvent {
  return { beat, midi, dur, vel };
}

function westminsterChimeNotes(): PianoNoteEvent[] {
  // Classic Westminster Quarters: E4-C4-D4-G3 / G3-D4-E4-C4 / E4-D4-C4-G3 / G3-D4-E4-C4
  const bell = (beat: number, midi: number, dur: number, vel: number): PianoNoteEvent[] => [
    n(beat, midi, dur, vel),
    n(beat, midi + 12, dur * 0.65, vel * 0.34), // subtle upper bell partial
    n(beat, midi - 12, dur * 1.15, vel * 0.42), // warm low bronze resonance
  ];

  const phrases: readonly (readonly [number, number, number, number])[] = [
    [64, 60, 62, 55], // Phrase 1: E4 C4 D4 G3
    [55, 62, 64, 60], // Phrase 2: G3 D4 E4 C4
    [64, 62, 60, 55], // Phrase 3: E4 D4 C4 G3
    [55, 62, 64, 60], // Phrase 4: G3 D4 E4 C4
  ];

  const notes: PianoNoteEvent[] = [];
  phrases.forEach((phrase, pIdx) => {
    const base = pIdx * 5;
    phrase.forEach((midi, i) => {
      const isLast = i === 3;
      notes.push(...bell(base + i, midi, isLast ? 2.1 : 1.15, isLast ? 0.84 : 0.78));
    });
  });

  // Closing tonic strike with full low bell decay
  notes.push(
    n(20, 48, 3.8, 0.74),
    n(20, 60, 3.6, 0.86),
    n(20, 67, 3.2, 0.56),
    n(20, 72, 2.8, 0.48),
  );
  return notes;
}

function breakBroadcastNotes(): PianoNoteEvent[] {
  // Bright glockenspiel-style octave motif for morning calisthenics intro
  const notes: PianoNoteEvent[] = [
    // Opening sparkle pickup
    n(0, 72, 0.45, 0.76), n(0, 84, 0.45, 0.42),
    n(0.5, 76, 0.45, 0.8), n(0.5, 88, 0.45, 0.44),
    n(1, 79, 0.7, 0.84), n(1, 91, 0.7, 0.46),
    n(2, 74, 0.45, 0.76), n(2.5, 76, 0.45, 0.8),
    n(3, 79, 0.85, 0.86), n(3, 67, 0.9, 0.52),

    // Bouncy middle arpeggio
    n(4, 81, 0.45, 0.82), n(4.5, 79, 0.45, 0.78),
    n(5, 76, 0.45, 0.8), n(5.5, 79, 0.45, 0.78),
    n(6, 77, 0.45, 0.78), n(6.5, 74, 0.45, 0.76),
    n(7, 76, 0.9, 0.82), n(7, 64, 0.95, 0.5),

    // Bright answering phrase
    n(8, 72, 0.45, 0.78), n(8, 60, 1.4, 0.48),
    n(8.5, 74, 0.45, 0.78),
    n(9, 76, 0.45, 0.82), n(9.5, 79, 0.45, 0.84),
    n(10, 81, 0.7, 0.86), n(10, 69, 1.2, 0.5),
    n(11, 79, 0.45, 0.8), n(11.5, 76, 0.45, 0.78),
    n(12, 74, 0.45, 0.78), n(12.5, 76, 0.45, 0.8),
    n(13, 72, 1.9, 0.86), n(13, 84, 1.5, 0.48),
    n(13, 60, 2.0, 0.56), n(13, 67, 1.8, 0.46),
  ];
  return notes;
}

function eveningDismissalNotes(): PianoNoteEvent[] {
  // Warm pentatonic sunset cadence with soft sustained low chords
  const melody: PianoNoteEvent[] = [
    n(0, 76, 1.4, 0.74), n(1.5, 74, 0.55, 0.68), n(2, 72, 1.6, 0.76),
    n(4, 69, 1.1, 0.72), n(5.5, 72, 0.8, 0.74), n(6.5, 74, 1.8, 0.78),
    n(9, 79, 1.4, 0.78), n(10.5, 76, 0.85, 0.72), n(11.5, 74, 1.1, 0.74),
    n(13, 72, 1.4, 0.76), n(14.5, 69, 0.9, 0.7), n(15.5, 67, 2.1, 0.74),
    // Gentle resolving tail
    n(18, 69, 1.1, 0.7), n(19.5, 72, 1.1, 0.74),
    n(21, 74, 1.3, 0.74), n(22.5, 72, 3.2, 0.78),
  ];
  const warmPad: PianoNoteEvent[] = [
    n(0, 48, 3.6, 0.44), n(0, 55, 3.4, 0.36),
    n(4, 53, 3.6, 0.42), n(4, 60, 3.4, 0.34),
    n(9, 48, 3.6, 0.44), n(9, 52, 3.2, 0.34),
    n(13, 45, 3.8, 0.42), n(13, 52, 3.6, 0.32),
    n(18, 53, 2.6, 0.4), n(21, 55, 1.4, 0.38),
    n(22.5, 48, 3.4, 0.48), n(22.5, 55, 3.2, 0.36), n(22.5, 64, 3.0, 0.32),
  ];
  return [...melody, ...warmPad];
}

export const CAMPUS_BROADCAST_CHIMES: readonly PianoSong[] = [
  {
    id: "bell_class",
    title: "上下课钟声",
    subtitle: "经典威斯敏斯特四句校园钟声",
    bpm: 72,
    lengthBeats: 24,
    notes: westminsterChimeNotes(),
  },
  {
    id: "bell_break",
    title: "大课间广播铃",
    subtitle: "海鸥翼主席台课间操开场前奏",
    bpm: 118,
    lengthBeats: 16,
    notes: breakBroadcastNotes(),
  },
  {
    id: "bell_evening",
    title: "晚风放学铃",
    subtitle: "夕阳与晚自习放学柔铃",
    bpm: 76,
    lengthBeats: 26,
    notes: eveningDismissalNotes(),
  },
];

export const BROADCAST_PRESET_MESSAGES: readonly BroadcastPresetMessage[] = [
  {
    id: "welcome",
    label: "欢迎漫游",
    text: "麓山梅溪湖实验中学 · 校园之声广播站 欢迎漫游校园",
  },
  {
    id: "break_time",
    label: "阳光大课间",
    text: "阳光大课间时间到了，请同学们有序前往田径场与篮球场活动",
  },
  {
    id: "afternoon",
    label: "午后微风",
    text: "午后微风正好，愿你在梅溪湖畔留下最轻松的青春记忆",
  },
  {
    id: "evening",
    label: "放学平安",
    text: "晚风轻拂麓山红砖，祝同学们放学平安、明天见",
  },
];
