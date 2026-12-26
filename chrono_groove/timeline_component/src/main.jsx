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
import { DROP_GAP, measureSlots, nearestSlotCollision, slotIndexFromId } from "./dnd.js";
import "./style.css";

function TimelineCard({ card, isNew = false, active = false, highlight = null, shiftClass = "" }) {
  const [isFlipped, setIsFlipped] = useState(false);

  if (!isNew) {
    const canFlip = card.qr_face === "reveal" && Boolean(card.qr_code);
    const flipCard = () => {
      if (canFlip) setIsFlipped((flipped) => !flipped);
    };
    const handleKeyDown = (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        flipCard();
      }
    };
    const actionLabel = isFlipped
      ? `Show details for ${card.title}`
      : `Show source QR code for ${card.title}`;
    const highlightClass = highlight === "correct" ? " just-placed" : highlight === "incorrect" ? " just-placed just-placed-incorrect" : "";
    const resultLabel = highlight === "incorrect" ? "Placed incorrectly" : "Just placed correctly";
    const interactiveProps = canFlip
      ? {
          role: "button",
          tabIndex: 0,
          "aria-label": highlight ? `${resultLabel}. ${actionLabel}` : actionLabel,
          "aria-pressed": isFlipped,
          onClick: flipCard,
          onKeyDown: handleKeyDown,
        }
      : {};

    return (
      <article
        className={`timeline-card revealed-card kind-${card.kind || "music"}${canFlip ? "" : " static-card"}${isFlipped ? " flipped" : ""}${highlightClass}${shiftClass}`}
        {...interactiveProps}
      >
        <div className="timeline-card-inner">
          <div className="timeline-card-face">
            {card.artwork && (
              <figure className="timeline-card-art" title={card.artwork.credit || undefined}>
                <img src={card.artwork.image} alt={card.artwork.alt} />
                {card.artwork.credit && <figcaption>{card.artwork.credit}</figcaption>}
              </figure>
            )}
            <div className="timeline-card-meta">{card.meta}</div>
            <div className="timeline-card-year">{card.year}</div>
            <div className="timeline-card-title">{card.title}</div>
            {card.composer && <div className="timeline-card-composer">{card.composer}</div>}
            <div className="timeline-card-note">{card.note}</div>
            {card.recording && <div className="timeline-card-recording">Listen to: {card.recording}</div>}
            {card.spotify_code && (
              <img
                className="timeline-card-spotify-code"
                src={card.spotify_code}
                alt={`Spotify code for ${card.title}`}
              />
            )}
          </div>
          {canFlip && (
            <div className="timeline-card-qr-face">
              {card.qr_code && <img className="timeline-card-qr" src={card.qr_code} alt={`QR code for ${card.title}`} />}
              <div className="timeline-card-qr-label">{card.qr_label || card.title}</div>
            </div>
          )}
        </div>
        {highlight === "incorrect" && <span className="incorrect-cross" aria-hidden="true" />}
      </article>
    );
  }

  const cardContents = (
    <>
      <div className="timeline-card-year">?</div>
      {card.qr_face === "question" && card.qr_code && (
        <img className="new-card-qr" src={card.qr_code} alt="QR code for the new track" />
      )}
      {card.question ? (
        <div className="timeline-card-question">{card.question}</div>
      ) : (
        <div className="timeline-card-title">New track</div>
      )}
    </>
  );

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
      aria-label="Drag the new card into your timeline"
    >
      {children}
    </article>
  );
}

function InsertionSlot({ index, selected, shiftClass = "" }) {
  const { isOver, setNodeRef } = useDroppable({ id: `slot:${index}` });
  return (
    <div
      ref={setNodeRef}
      data-slot-index={index}
      className={`insertion-slot${isOver ? " over" : ""}${selected ? " selected" : ""}${shiftClass}`}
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
  const isReadOnly = Boolean(args.read_only);
  const highlightId = args.highlight_id == null ? null : String(args.highlight_id);
  const highlightStatus = args.highlight_status === "incorrect" ? "incorrect" : "correct";
  const selectedIndex = Math.min(Math.max(args.selected_index || 0, 0), cards.length);
  const newCard = args.new_card || {};
  const [localIndex, setLocalIndex] = useState(selectedIndex);
  const [dragging, setDragging] = useState(false);
  const [targetSlot, setTargetSlot] = useState(null);
  const shellRef = useRef(null);
  const slotMetrics = useRef([]);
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
      const widthBasedCardWidth = window.innerWidth < 600 ? 164 : Math.min(280, Math.max(196, window.innerWidth * 0.2));
      const heightBasedCardWidth = Math.max(128, Math.floor(window.parent.innerHeight * 0.36));
      const cardWidth = Math.min(widthBasedCardWidth, heightBasedCardWidth);
      document.documentElement.style.setProperty("--timeline-card-width", `${cardWidth}px`);
      Streamlit.setFrameHeight(Math.ceil(cardWidth * 1.4) + 40);
    }

    window.addEventListener("resize", updateFrameHeight);
    window.parent.addEventListener("resize", updateFrameHeight);
    updateFrameHeight();
    return () => {
      window.removeEventListener("resize", updateFrameHeight);
      window.parent.removeEventListener("resize", updateFrameHeight);
    };
  }, [cards.length, isReadOnly]);

  // The gap that opens around the active slot is drawn with transforms only, so
  // the row never reflows and the dragged card keeps tracking the pointer exactly.
  const collisionDetection = (event) => nearestSlotCollision(slotMetrics.current, event);

  function handleDragStart() {
    slotMetrics.current = measureSlots(
      shellRef.current ? shellRef.current.querySelectorAll(".insertion-slot") : [],
    );
    setDragging(true);
    setTargetSlot(localIndex);
  }

  function handleDragOver(event) {
    setTargetSlot(slotIndexFromId(event.over?.id));
  }

  function handleDragEnd(event) {
    const index = slotIndexFromId(event.over?.id);
    setDragging(false);
    setTargetSlot(null);
    slotMetrics.current = [];
    if (index === null) return;
    setLocalIndex(index);
    Streamlit.setComponentValue(index);
  }

  function handleDragCancel() {
    setDragging(false);
    setTargetSlot(null);
    slotMetrics.current = [];
  }

  function cardShift(index) {
    if (!dragging || targetSlot === null) return "";
    return index < targetSlot ? " drop-before" : " drop-after";
  }

  function slotShift(index) {
    if (!dragging || targetSlot === null) return "";
    if (index < targetSlot) return " drop-before";
    if (index > targetSlot) return " drop-after";
    return " drop-target";
  }

  return (
    <DndContext
      sensors={sensors}
      collisionDetection={collisionDetection}
      onDragStart={handleDragStart}
      onDragOver={handleDragOver}
      onDragEnd={handleDragEnd}
      onDragCancel={handleDragCancel}
    >
      <div className="timeline-shell" ref={shellRef}>
        <div className="timeline-scroll">
          <div className={`timeline-row${dragging ? " is-dragging" : ""}`} style={{ "--drop-gap": DROP_GAP }}>
            {!isReadOnly && <InsertionSlot index={0} selected={localIndex === 0} shiftClass={slotShift(0)} />}
            {cards.map((card, index) => (
              <React.Fragment key={card.id}>
                {!isReadOnly && index === localIndex && <TimelineCard card={newCard} isNew active />}
                <TimelineCard
                  card={card}
                  shiftClass={cardShift(index)}
                  highlight={highlightId !== null && String(card.id) === highlightId ? highlightStatus : null}
                />
                {!isReadOnly && (
                  <InsertionSlot
                    index={index + 1}
                    selected={localIndex === index + 1}
                    shiftClass={slotShift(index + 1)}
                  />
                )}
              </React.Fragment>
            ))}
            {!isReadOnly && cards.length === localIndex && <TimelineCard card={newCard} isNew active />}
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