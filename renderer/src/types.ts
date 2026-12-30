/**
 * Shared TypeScript data contracts mirroring pipeline/models.py.
 */

export type SceneLayout =
  | "full_bleed"
  | "split_screen"
  | "stat_callout"
  | "timeline"
  | "quote_bubble";

export type MotionType = "zoom_in" | "zoom_out" | "pan_left" | "pan_right";

export type SfxType = "whoosh" | "pop" | "ding" | "typewriter";

export interface Chapter {
  title: string;
  start_sec: number;
}

export interface WordTimestamp {
  word: string;
  start: number;
  end: number;
}

export interface AudioMeta {
  voiceover_path: string;
  duration_sec: number;
  bgm_path: string;
  words: WordTimestamp[];
}

export interface OverlayData {
  // stat_callout
  stat_value?: string | null;
  stat_label?: string | null;
  subtext?: string | null;
  // timeline
  year?: string | null;
  milestone?: string | null;
  detail?: string | null;
  // quote_bubble
  speaker?: string | null;
  quote?: string | null;
  // split_screen
  left_label?: string | null;
  right_label?: string | null;
  left_detail?: string | null;
  right_detail?: string | null;
  // full_bleed
  caption_tag?: string | null;
  highlight_text?: string | null;
}

export interface Scene {
  id: string;
  chapter_index: number;
  start_sec: number;
  end_sec: number;
  narration_text: string;
  layout: SceneLayout;
  image_prompt: string;
  image_path: string;
  motion: MotionType;
  overlay_data?: OverlayData | null;
  sfx?: SfxType | null;
}

export interface Storyboard {
  episode_id: string;
  persona_name: string;
  title: string;
  description: string;
  tags: string[];
  thumbnail_hook_text: string;
  chapters: Chapter[];
  audio: AudioMeta;
  scenes: Scene[];
}
