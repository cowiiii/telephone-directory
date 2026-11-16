import { useLayoutEffect, useRef } from "react";
import type { ReactNode, SyntheticEvent } from "react";

type DialogProps = {
  title: string;
  busy: boolean;
  onClose: () => void;
  children: ReactNode;
};

// вход: props — заголовок, состояние отправки, обработчик закрытия и содержимое
// выход: разметка модального диалога
// назначение: открыть форму с клавиатурным фокусом внутри и поддержать Escape
export function Dialog({ title, busy, onClose, children }: DialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);

  // вход: нет
  // выход: функция закрытия диалога при снятии компонента
  // назначение: открыть нативный диалог и сохранить фокус вызывающей кнопки
  useLayoutEffect(function openDialog() {
    const element = dialog.current!;
    const previous = document.activeElement;
    element.showModal();
    element.querySelector<HTMLElement>("[data-initial-focus]")?.focus();

    // вход: нет
    // выход: нет
    // назначение: закрыть диалог и вернуть фокус кнопке, если она ещё на странице
    return function closeDialog() {
      element.close();
      if (previous instanceof HTMLElement && previous.isConnected) {
        previous.focus();
      } else {
        document.getElementById("main-content")?.focus();
      }
    };
  }, []);

  // вход: event — событие закрытия диалога клавишей Escape
  // выход: нет
  // назначение: использовать тот же порядок закрытия, что у кнопки отмены
  function handleCancel(event: SyntheticEvent<HTMLDialogElement>) {
    event.preventDefault();
    if (!busy) onClose();
  }

  return (
    <dialog ref={dialog} className="dialog" aria-labelledby="dialog-title" onCancel={handleCancel}>
      <header className="dialog-heading">
        <h2 id="dialog-title">{title}</h2>
        <button type="button" className="icon-button" aria-label="Закрыть" title="Закрыть" onClick={onClose} disabled={busy}>
          <span aria-hidden="true">×</span>
        </button>
      </header>
      {children}
    </dialog>
  );
}

type ActionsProps = {
  label: string;
  busy: boolean;
  onClose: () => void;
  destructive?: boolean;
};

// вход: props — подпись действия, признак отправки, обработчик отмены и стиль удаления
// выход: разметка действий диалога
// назначение: дать одинаковые действия сохранения и отмены всем формам
export function DialogActions({ label, busy, onClose, destructive = false }: ActionsProps) {
  return (
    <div className="dialog-actions">
      <button type="button" className="button secondary" onClick={onClose} disabled={busy} data-initial-focus={destructive ? "" : undefined}>
        Отмена
      </button>
      <button type="submit" className={destructive ? "button danger" : "button primary"} disabled={busy}>
        {busy ? "Подождите…" : label}
      </button>
    </div>
  );
}
