import { useEffect, useState } from "preact/hooks";
import type { CampusServices } from "../../kernel/contracts";
import type { AuditoriumPianoActivity } from "../activities/piano/pianoActivity";
import { PianoPanel } from "./PianoPanel";
import { TouchControls, isCoarsePointerDevice } from "./TouchControls";

export interface SandboxRootProps {
  services: CampusServices;
  piano: AuditoriumPianoActivity;
  getHudContext: () => { introVisible: boolean; hasInteractPrompt: boolean };
  subscribeHudContext: (fn: () => void) => () => void;
}

export function SandboxRoot({
  services,
  piano,
  getHudContext,
  subscribeHudContext,
}: SandboxRootProps) {
  const [pianoState, setPianoState] = useState(() => piano.getUiState());
  const [hudCtx, setHudCtx] = useState(() => getHudContext());
  const [coarsePointer, setCoarsePointer] = useState(() => isCoarsePointerDevice());

  useEffect(() => {
    setPianoState(piano.getUiState());
    return piano.subscribe(() => setPianoState(piano.getUiState()));
  }, [piano]);

  useEffect(() => {
    setHudCtx(getHudContext());
    return subscribeHudContext(() => setHudCtx(getHudContext()));
  }, [getHudContext, subscribeHudContext]);

  useEffect(() => {
    const mq = window.matchMedia?.("(pointer: coarse)");
    if (!mq) return;
    const update = () => setCoarsePointer(isCoarsePointerDevice());
    mq.addEventListener?.("change", update);
    return () => mq.removeEventListener?.("change", update);
  }, []);

  if (hudCtx.introVisible) return null;

  const triggerInteract = () => {
    window.dispatchEvent(new KeyboardEvent("keydown", { code: "KeyE", key: "e", bubbles: true }));
  };

  return (
    <div class="v3-root">
      <PianoPanel state={pianoState} activity={piano} />
      <TouchControls
        controller={services.controller}
        visible={coarsePointer && !pianoState.panelOpen}
        canInteract={hudCtx.hasInteractPrompt}
        onInteract={triggerInteract}
      />
    </div>
  );
}
