import { useEffect, useState } from "preact/hooks";
import type { CampusServices } from "../../kernel/contracts";
import type { BasketballActivity } from "../activities/basketball/basketballActivity";
import type { BroadcastActivity } from "../activities/broadcast/broadcastActivity";
import type { AuditoriumPianoActivity } from "../activities/piano/pianoActivity";
import { BasketballPanel } from "./BasketballPanel";
import { BroadcastPanel } from "./BroadcastPanel";
import { PianoPanel } from "./PianoPanel";
import { TouchControls, isCoarsePointerDevice } from "./TouchControls";

export interface SandboxRootProps {
  services: CampusServices;
  piano: AuditoriumPianoActivity;
  basketball: BasketballActivity;
  broadcast: BroadcastActivity;
  getHudContext: () => { introVisible: boolean; hasInteractPrompt: boolean };
  subscribeHudContext: (fn: () => void) => () => void;
}

export function SandboxRoot({
  services,
  piano,
  basketball,
  broadcast,
  getHudContext,
  subscribeHudContext,
}: SandboxRootProps) {
  const [pianoState, setPianoState] = useState(() => piano.getUiState());
  const [bballState, setBballState] = useState(() => basketball.getUiState());
  const [broadcastState, setBroadcastState] = useState(() => broadcast.getUiState());
  const [hudCtx, setHudCtx] = useState(() => getHudContext());
  const [coarsePointer, setCoarsePointer] = useState(() => isCoarsePointerDevice());
  const [hudOverlayOpen, setHudOverlayOpen] = useState(false);

  useEffect(() => {
    setPianoState(piano.getUiState());
    return piano.subscribe(() => setPianoState(piano.getUiState()));
  }, [piano]);

  useEffect(() => {
    setBballState(basketball.getUiState());
    return basketball.subscribe(() => setBballState(basketball.getUiState()));
  }, [basketball]);

  useEffect(() => {
    setBroadcastState(broadcast.getUiState());
    return broadcast.subscribe(() => setBroadcastState(broadcast.getUiState()));
  }, [broadcast]);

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

  useEffect(() => {
    const hudEl = document.getElementById("campus-hud");
    if (!hudEl) return;
    const sync = () => setHudOverlayOpen(hudEl.dataset.overlayOpen === "true");
    sync();
    const obs = new MutationObserver(sync);
    obs.observe(hudEl, { attributes: true, attributeFilter: ["data-overlay-open"] });
    return () => obs.disconnect();
  }, []);

  if (hudCtx.introVisible) return null;

  const modalOpen = pianoState.panelOpen || broadcastState.panelOpen || hudOverlayOpen;
  const triggerInteract = () => {
    window.dispatchEvent(new KeyboardEvent("keydown", { code: "KeyE", key: "e", bubbles: true }));
  };

  return (
    <div class="v3-root">
      <PianoPanel state={pianoState} activity={piano} />
      <BasketballPanel state={bballState} activity={basketball} />
      <BroadcastPanel state={broadcastState} activity={broadcast} />
      <TouchControls
        controller={services.controller}
        visible={coarsePointer && !modalOpen}
        canInteract={hudCtx.hasInteractPrompt}
        onInteract={triggerInteract}
      />
    </div>
  );
}
