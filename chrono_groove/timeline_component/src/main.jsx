import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  TouchSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { Streamlit, withStreamlitConnection } from "streamlit-component-lib";
import "./style.css";

function TimelineCard({ card, isNew = false, active = false, qrCode }) {
  const cardContents = (
    <>
      <div className="timeline-card-year">{isNew ? "?" : card.year}</div>
      {isNew && qrCode && <img className="new-card-qr" src={qrCode} alt="QR code for the new track" />}
      <div className="timeline-card-title">{isNew ? "New track" : card.title}</div>
      {!isNew && <div className="timeline-card-composer">{card.composer}</div>}
      {!isNew && <div className="timeline-card-note">{card.year_note}</div>}
    </>
  );

  if (!isNew) {
    return <article className="timeline-card">{cardContents}</article>;
  }

  return <DraggableCard active={active}>{cardContents}</DraggableCard>;
}

function DraggableCard({ children, active }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id: "new-card" });
  const style = {
    transform: CSS.Translate.toString(transform),
    touchAction: "none",
  };

  return (
    <article
      ref={setNodeRef}
      className={`timeline-card new-card${active ? " selected" : ""}${isDragging ? " dragging" : ""}`}
      style={style}
      {...listeners}
      {...attributes}
      aria-label="Drag the new track into your timeline"
    >
      {children}
    </article>
  );
}

function InsertionSlot({ index, selected }) {
  const { isOver, setNodeRef } = useDroppable({ id: `slot:${index}` });
  return (
    <div
      ref={setNodeRef}
      className={`insertion-slot${isOver ? " over" : ""}${selected ? " selected" : ""}`}
      aria-label={`Place new card at position ${index + 1}`}
      role="button"
      tabIndex={0}
      onClick={() => Streamlit.setComponentValue(index)}
      onKeyDown={(event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          Streamlit.setComponentValue(index);
        }
      }}
    >
      <span>{selected ? "Selected" : "Drop here"}</span>
    </div>
  );
}

function TimelinePlacement({ args }) {
  const cards = args.cards || [];
  const selectedIndex = Math.min(Math.max(args.selected_index || 0, 0), cards.length);
  const [localIndex, setLocalIndex] = useState(selectedIndex);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const shellRef = useRef(null);
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 180, tolerance: 6 } }),
    useSensor(KeyboardSensor),
  );

  useEffect(() => {
    setLocalIndex(selectedIndex);
  }, [selectedIndex]);

  useEffect(() => {
    function updateFrameHeight() {
      const fullscreen = Boolean(document.fullscreenElement);
      const cardWidth = window.innerWidth < 600 ? 164 : Math.min(280, Math.max(196, window.innerWidth * 0.2));
      setIsFullscreen(fullscreen);
      Streamlit.setFrameHeight(fullscreen ? window.innerHeight : Math.ceil(cardWidth * 1.4) + 78);
    }

    document.addEventListener("fullscreenchange", updateFrameHeight);
    window.addEventListener("resize", updateFrameHeight);
    updateFrameHeight();
    return () => {
      document.removeEventListener("fullscreenchange", updateFrameHeight);
      window.removeEventListener("resize", updateFrameHeight);
    };
  }, [cards.length]);

  async function toggleFullscreen() {
    if (document.fullscreenElement) {
      await document.exitFullscreen();
    } else {
      await shellRef.current?.requestFullscreen();
    }
  }

  function handleDragEnd(event) {
    const overId = String(event.over?.id || "");
    if (overId.startsWith("slot:")) {
      const index = Number(overId.slice(5));
      setLocalIndex(index);
      Streamlit.setComponentValue(index);
    }
  }

  return (
    <DndContext sensors={sensors} onDragEnd={handleDragEnd}>
      <div ref={shellRef} className={`timeline-shell${isFullscreen ? " fullscreen" : ""}`}>
        <div className="timeline-toolbar">
          <button type="button" onClick={toggleFullscreen} aria-pressed={isFullscreen}>
            {isFullscreen ? "Exit fullscreen" : "Fullscreen"}
          </button>
        </div>
        <div className="timeline-scroll">
          <div className="timeline-row">
            <InsertionSlot index={0} selected={localIndex === 0} />
            {cards.map((card, index) => (
              <React.Fragment key={card.id}>
                {index === localIndex && <TimelineCard card={args.new_card || {}} isNew active qrCode={args.qr_code} />}
                <TimelineCard card={card} />
                <InsertionSlot index={index + 1} selected={localIndex === index + 1} />
              </React.Fragment>
            ))}
            {cards.length === localIndex && <TimelineCard card={args.new_card || {}} isNew active qrCode={args.qr_code} />}
          </div>
        </div>
      </div>
    </DndContext>
  );
}

function TimelinePlacementComponent(props) {
  return <TimelinePlacement args={props.args} />;
}

const ConnectedTimelinePlacement = withStreamlitConnection(TimelinePlacementComponent);
createRoot(document.getElementById("root")).render(<ConnectedTimelinePlacement />);