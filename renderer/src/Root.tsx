import React from "react";
import { Composition } from "remotion";
import type { Storyboard } from "./types";
import { MainVideo, type MainVideoProps } from "./MainVideo";
import { ThumbnailComposition, type ThumbnailProps } from "./ThumbnailComposition";

const DEFAULT_STORYBOARD: Storyboard = {
  episode_id: "default-preview",
  persona_name: "Verghese Kurien",
  title: "How a Milk-Hater Made India #1 in Dairy | Verghese Kurien",
  description: "Preview episode storyboard.",
  tags: ["Verghese Kurien", "Amul", "India"],
  thumbnail_hook_text: "HE HATED MILK",
  chapters: [{ title: "The Reluctant Engineer", start_sec: 0 }],
  audio: {
    voiceover_path: "",
    duration_sec: 15,
    bgm_path: "",
    words: [
      { word: "The", start: 0.1, end: 0.3 },
      { word: "man", start: 0.3, end: 0.6 },
      { word: "who", start: 0.6, end: 0.85 },
      { word: "built", start: 0.85, end: 1.2 },
      { word: "Amul", start: 1.2, end: 1.7 },
      { word: "hated", start: 1.7, end: 2.15 },
      { word: "milk.", start: 2.15, end: 2.8 },
    ],
  },
  scenes: [
    {
      id: "scene_01",
      chapter_index: 0,
      start_sec: 0,
      end_sec: 15,
      narration_text: "The man who built Amul hated milk.",
      layout: "full_bleed",
      image_prompt: "Editorial illustration placeholder",
      image_path: "",
      motion: "zoom_in",
      overlay_data: {
        caption_tag: "ANAND, 1949",
        highlight_text: "The Reluctant Dairy Genius",
      },
      sfx: null,
    },
  ],
};

const FPS = 30;

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition<any, MainVideoProps>
        id="MainVideo"
        component={MainVideo}
        width={1920}
        height={1080}
        fps={FPS}
        durationInFrames={15 * FPS}
        defaultProps={{ storyboard: DEFAULT_STORYBOARD }}
        calculateMetadata={({ props }) => {
          const lastSceneEnd =
            props.storyboard.scenes.length > 0
              ? Math.max(...props.storyboard.scenes.map((s) => s.end_sec))
              : 15;
          const durationSec = Math.max(
            props.storyboard.audio.duration_sec || 0,
            lastSceneEnd,
            1
          );
          return {
            durationInFrames: Math.max(30, Math.ceil(durationSec * FPS)),
            fps: FPS,
            width: 1920,
            height: 1080,
          };
        }}
      />

      <Composition<any, ThumbnailProps>
        id="Thumbnail"
        component={ThumbnailComposition}
        width={1280}
        height={720}
        fps={FPS}
        durationInFrames={1}
        defaultProps={{ storyboard: DEFAULT_STORYBOARD }}
      />
    </>
  );
};
