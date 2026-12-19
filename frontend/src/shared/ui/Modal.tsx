"use client";

import { useEffect, useRef } from "react";
import type { ReactNode } from "react";
import styles from "./Modal.module.css";

type Props = {
  // The id of the element that names the dialog (its heading).
  labelledBy?: string;
  // Called when the dialog closes, also with the Escape key.
  onClose: () => void;
  children: ReactNode;
};

// A modal on the <dialog> element of the browser: it keeps the focus inside,
// and it closes with the Escape key on its own (and then fires "close").
export function Modal({ labelledBy, onClose, children }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  return (
    <dialog
      ref={dialogRef}
      className={styles.dialog}
      aria-labelledby={labelledBy}
      onClose={onClose}
    >
      {children}
    </dialog>
  );
}
