import React from "react";
import { Audio, Sequence, staticFile, useVideoConfig } from "remotion";
import type { AudioMeta, Scene, SfxType } from "../types";

interface AudioMixProps {
  audio: AudioMeta;
  scenes: Scene[];
}

const SFX_FILE_MAP: Record<SfxType, string> = {
  whoosh: "sfx/whoosh.wav",
  pop: "sfx/pop.wav",
  ding: "sfx/ding.wav",
  typewriter: "sfx/typewriter.wav",
};

const SFX_VOLUME_MAP: Record<SfxType, number> = {
  whoosh: 0.28,
  pop: 0.34,
  ding: 0.30,
  typewriter: 0.26,
};

/**
 * Voiceover at 100% + looping BGM auto-ducked to ~12% + scene-transition SFX triggers.
 */
export const AudioMix: React.FC<AudioMixProps> = ({ audio, scenes }) => {
  const { fps } = useVideoConfig();

  return (
    <>
      {audio.voiceover_path ? (
        <Audio src={staticFile(audio.voiceover_path)} volume={1.0} />
      ) : null}

      {audio.bgm_path ? (
        <Audio src={staticFile(audio.bgm_path)} volume={0.12} loop />
      ) : null}

      {scenes.map((scene) => {
        if (!scene.sfx) return null;
        const fromFrame = Math.max(0, Math.round(scene.start_sec * fps));
        const sfxPath = SFX_FILE_MAP[scene.sfx];
        if (!sfxPath) return null;
        return (
          <Sequence
            key={`sfx-${scene.id}`}
            from={fromFrame}
            durationInFrames={Math.round(fps * 1.2)}
          >
            <Audio
              src={staticFile(sfxPath)}
              volume={SFX_VOLUME_MAP[scene.sfx] ?? 0.28}
            />
          </Sequence>
        );
      })}
    </>
  );
};
