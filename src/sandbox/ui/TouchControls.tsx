import { useEffect, useRef, useState } from "preact/hooks";
import type { FpsController } from "../../player/fpsController";

export interface TouchControlsProps {
  controller: FpsController;
  visible: boolean;
  canInteract: boolean;
  onInteract: () => void;
}

const JOY_MAX_RADIUS = 42;
const LOOK_SENSITIVITY = 1.45;

export function isCoarsePointerDevice(): boolean {
  if (typeof window === "undefined") return false;
  return Boolean(
    window.matchMedia?.("(pointer: coarse)").matches && (navigator.maxTouchPoints ?? 0) > 0,
  );
}

/**
 * Lightweight multi-touch controls for coarse-pointer mobile devices.
 * Left thumbstick drives FpsController.setVirtualMove(); right viewport drag rotates camera;
 * isolated pointerIds ensure moving + looking + tapping jump/interact work simultaneously.
 */
export function TouchControls({
  controller,
  visible,
  canInteract,
  onInteract,
}: TouchControlsProps) {
  const [joyActive, setJoyActive] = useState(false);
  const [knobOffset, setKnobOffset] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [sprintOn, setSprintOn] = useState(false);

  const joyPointerId = useRef<number | null>(null);
  const joyOrigin = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const lookPointerId = useRef<number | null>(null);
  const lookLast = useRef<{ x: number; y: number }>({ x: 0, y: 0 });

  useEffect(() => {
    if (!visible) {
      joyPointerId.current = null;
      lookPointerId.current = null;
      setJoyActive(false);
      setKnobOffset({ x: 0, y: 0 });
      setSprintOn(false);
      controller.setVirtualMove(0, 0);
      controller.setVirtualSprint(false);
    }
    return () => {
      controller.setVirtualMove(0, 0);
      controller.setVirtualSprint(false);
    };
  }, [controller, visible]);

  if (!visible) return null;

  const updateJoystick = (clientX: number, clientY: number) => {
    const dx = clientX - joyOrigin.current.x;
    const dy = clientY - joyOrigin.current.y;
    const dist = Math.hypot(dx, dy);
    const scale = dist > JOY_MAX_RADIUS ? JOY_MAX_RADIUS / dist : 1;
    const cx = dx * scale;
    const cy = dy * scale;
    setKnobOffset({ x: cx, y: cy });
    const normX = cx / JOY_MAX_RADIUS;
    const normY = -cy / JOY_MAX_RADIUS; // screen up -> forward +1
    const deadzone = 0.1;
    const right = Math.abs(normX) < deadzone ? 0 : normX;
    const fwd = Math.abs(normY) < deadzone ? 0 : normY;
    controller.setVirtualMove(fwd, right);
  };

  const resetJoystick = () => {
    joyPointerId.current = null;
    setJoyActive(false);
    setKnobOffset({ x: 0, y: 0 });
    controller.setVirtualMove(0, 0);
  };

  const onJoyDown = (e: PointerEvent) => {
    if (joyPointerId.current !== null) return;
    e.preventDefault();
    e.stopPropagation();
    const target = e.currentTarget as HTMLElement;
    const rect = target.getBoundingClientRect();
    joyPointerId.current = e.pointerId;
    joyOrigin.current = { x: rect.left + rect.width * 0.5, y: rect.top + rect.height * 0.5 };
    try {
      target.setPointerCapture(e.pointerId);
    } catch {
      // ignore synthetic pointer events
    }
    setJoyActive(true);
    updateJoystick(e.clientX, e.clientY);
  };

  const onJoyMove = (e: PointerEvent) => {
    if (joyPointerId.current !== e.pointerId) return;
    e.preventDefault();
    updateJoystick(e.clientX, e.clientY);
  };

  const onJoyUp = (e: PointerEvent) => {
    if (joyPointerId.current !== e.pointerId) return;
    e.preventDefault();
    resetJoystick();
  };

  const onLookDown = (e: PointerEvent) => {
    if (lookPointerId.current !== null) return;
    e.preventDefault();
    lookPointerId.current = e.pointerId;
    lookLast.current = { x: e.clientX, y: e.clientY };
    try {
      (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
    } catch {
      // ignore
    }
  };

  const onLookMove = (e: PointerEvent) => {
    if (lookPointerId.current !== e.pointerId) return;
    e.preventDefault();
    const dx = (e.clientX - lookLast.current.x) * LOOK_SENSITIVITY;
    const dy = (e.clientY - lookLast.current.y) * LOOK_SENSITIVITY;
    lookLast.current = { x: e.clientX, y: e.clientY };
    controller.applyLookDelta(dx, dy);
  };

  const onLookUp = (e: PointerEvent) => {
    if (lookPointerId.current !== e.pointerId) return;
    e.preventDefault();
    lookPointerId.current = null;
  };

  const toggleSprint = (e: PointerEvent) => {
    e.preventDefault();
    e.stopPropagation();
    const next = !sprintOn;
    setSprintOn(next);
    controller.setVirtualSprint(next);
  };

  return (
    <div class="v3-touch-layer" aria-label="移动端触控操作">
      <div
        class="v3-touch-look"
        onPointerDown={onLookDown}
        onPointerMove={onLookMove}
        onPointerUp={onLookUp}
        onPointerCancel={onLookUp}
      />

      <div
        class={`v3-joy-zone${joyActive ? " is-active" : ""}`}
        onPointerDown={onJoyDown}
        onPointerMove={onJoyMove}
        onPointerUp={onJoyUp}
        onPointerCancel={onJoyUp}
      >
        <div class="v3-joy-ring">
          <div
            class="v3-joy-knob"
            style={{ transform: `translate3d(${knobOffset.x}px, ${knobOffset.y}px, 0)` }}
          />
        </div>
      </div>

      <div class="v3-touch-actions">
        <button
          type="button"
          class={`v3-touch-btn is-sprint${sprintOn ? " is-active" : ""}`}
          onPointerDown={toggleSprint}
        >
          奔跑
        </button>
        {canInteract && (
          <button
            type="button"
            class="v3-touch-btn is-interact"
            onPointerDown={(e) => {
              e.preventDefault();
              e.stopPropagation();
              onInteract();
            }}
          >
            互动 E
          </button>
        )}
        <button
          type="button"
          class="v3-touch-btn is-jump"
          onPointerDown={(e) => {
            e.preventDefault();
            e.stopPropagation();
            controller.triggerJump();
          }}
        >
          跳跃
        </button>
      </div>
    </div>
  );
}
