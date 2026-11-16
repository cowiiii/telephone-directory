import { useState } from "react";
import type { FormEvent } from "react";
import { ApiError, CONTACTS_URL, GROUPS_URL, jsonRequest, request, useMutation } from "./api";
import type { Contact, ContactInput, Group } from "./api";
import { Dialog, DialogActions } from "./Dialog";

type Errors = Record<string, string>;
type FormProps = { onClose: () => void; onSaved: (message: string) => void };

// вход: error — полученная ошибка API, field — имя поля
// выход: сообщение, привязанное к полю, если оно есть
// назначение: показать уточнение сервера рядом с нужным полем
function serverField(error: ApiError | null, field: string) {
  for (const detail of error?.details ?? []) {
    if (detail.field === field) return detail.message;
  }
}

// вход: props — идентификатор поля и текст ошибки
// выход: разметка сообщения ошибки или null
// назначение: связать сообщение об ошибке с подписью элемента формы
function FieldError({ field, message }: { field: string; message?: string }) {
  return message ? <span id={field + "-error"} className="field-error" role="alert">{message}</span> : null;
}

// вход: field — имя поля, error — текст ошибки, если она есть
// выход: атрибуты доступности для элемента формы
// назначение: озвучить состояние проверки поля и связанное сообщение
function fieldAttributes(field: string, error?: string) {
  return { id: field, name: field, "aria-invalid": Boolean(error), "aria-describedby": error ? field + "-error" : undefined };
}

// вход: form — HTML-форма контакта
// выход: подготовленные данные контакта и ошибки полей
// назначение: проверить основные правила в браузере до отправки на сервер
function readContactForm(form: HTMLFormElement): { payload: ContactInput; errors: Errors } {
  const data = new FormData(form);
  const rawPhone = String(data.get("phone") ?? "");
  const note = String(data.get("note") ?? "");
  const payload: ContactInput = {
    name: String(data.get("name") ?? "").trim(),
    phone: rawPhone.trim(),
    email: String(data.get("email") ?? "").trim(),
    group_id: Number(data.get("group_id")),
    note: note.trim() ? note : null,
  };
  const errors: Errors = {};
  if (!payload.name || payload.name.length > 120) errors.name = "Введите имя длиной от 1 до 120 символов.";
  const digits = payload.phone.replace(/[^0-9]/g, "");
  if (rawPhone.length > 32 || !/^\+?[0-9 ()-]+$/.test(payload.phone) || digits.length < 5 || digits.length > 20) {
    errors.phone = "Введите телефон с 5–20 цифрами, длиной до 32 символов.";
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(payload.email) || payload.email.length > 254) {
    errors.email = "Введите корректный email.";
  }
  if (!payload.group_id) errors.group_id = "Выберите группу.";
  if (note.length > 2000) errors.note = "Введите не более 2000 символов.";
  return { payload, errors };
}

type ContactFormProps = FormProps & { contact?: Contact; groups: Group[]; selectedGroup: number | null };

// вход: props — редактируемый контакт, группы, текущий фильтр и действия диалога
// выход: форма создания или редактирования контакта
// назначение: проверять поля и сохранять контакт через core API
export function ContactForm({ contact, groups, selectedGroup, onClose, onSaved }: ContactFormProps) {
  const [validation, setValidation] = useState<Errors>({});
  const mutation = useMutation();

  // вход: event — отправка формы контакта
  // выход: нет
  // назначение: проверить ввод, сохранить контакт и обновить список после успеха
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    mutation.resetError();
    const form = event.currentTarget;
    const { payload, errors } = readContactForm(form);
    setValidation(errors);
    const [firstError] = Object.keys(errors);
    if (firstError) {
      const field = form.elements.namedItem(firstError);
      if (field instanceof HTMLElement) field.focus();
      return;
    }

    // вход: нет
    // выход: Promise после сохранения контакта
    // назначение: отправить POST для новой записи или PATCH для существующей
    void mutation.run(async function saveContact() {
      const path = contact ? CONTACTS_URL + "/" + contact.id : CONTACTS_URL;
      await request<Contact>(path, jsonRequest(contact ? "PATCH" : "POST", payload));
      onSaved(contact ? "Контакт обновлён." : "Контакт добавлен.");
    });
  }

  const nameError = validation.name ?? serverField(mutation.error, "name");
  const phoneError = validation.phone ?? serverField(mutation.error, "phone");
  const emailError = validation.email ?? serverField(mutation.error, "email");
  const groupError = validation.group_id ?? serverField(mutation.error, "group_id");
  const noteError = validation.note ?? serverField(mutation.error, "note");

  return (
    <Dialog title={contact ? "Редактировать контакт" : "Новый контакт"} busy={mutation.busy} onClose={onClose}>
      <form noValidate onSubmit={handleSubmit} className="form">
        {mutation.error && <p className="error-box" role="alert">{mutation.error.message}</p>}
        <fieldset className="form-grid" disabled={mutation.busy}>
          <div className="field">
            <label htmlFor="name">Имя <span aria-hidden="true">*</span></label>
            <input {...fieldAttributes("name", nameError)} defaultValue={contact?.name} autoComplete="name" required data-initial-focus />
            <FieldError field="name" message={nameError} />
          </div>
          <div className="field">
            <label htmlFor="phone">Телефон <span aria-hidden="true">*</span></label>
            <input {...fieldAttributes("phone", phoneError)} defaultValue={contact?.phone} type="tel" autoComplete="tel" placeholder="+7 (999) 123-45-67" required />
            <FieldError field="phone" message={phoneError} />
          </div>
          <div className="field">
            <label htmlFor="email">Email <span aria-hidden="true">*</span></label>
            <input {...fieldAttributes("email", emailError)} defaultValue={contact?.email} type="email" autoComplete="email" required />
            <FieldError field="email" message={emailError} />
          </div>
          <div className="field">
            <label htmlFor="group_id">Группа <span aria-hidden="true">*</span></label>
            <select {...fieldAttributes("group_id", groupError)} defaultValue={contact?.group_id ?? selectedGroup ?? ""} required>
              <option value="" disabled>Выберите группу</option>
              {groups.map(
                // вход: group — вариант группы
                // выход: элемент списка вариантов
                // назначение: предложить существующую группу по её идентификатору
                (group) => <option key={group.id} value={group.id}>{group.name}</option>,
              )}
            </select>
            <FieldError field="group_id" message={groupError} />
          </div>
          <div className="field form-wide">
            <label htmlFor="note">Примечание</label>
            <textarea {...fieldAttributes("note", noteError)} defaultValue={contact?.note ?? ""} rows={3} />
            <FieldError field="note" message={noteError} />
          </div>
        </fieldset>
        <DialogActions label="Сохранить" busy={mutation.busy} onClose={onClose} />
      </form>
    </Dialog>
  );
}

// вход: props — существующая группа при переименовании и действия диалога
// выход: форма создания или переименования группы
// назначение: сохранить непустое название группы через core API
export function GroupForm({ group, onClose, onSaved }: FormProps & { group?: Group }) {
  const [validation, setValidation] = useState<string>();
  const mutation = useMutation();

  // вход: event — отправка формы группы
  // выход: нет
  // назначение: проверить название и сохранить его в справочнике
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    mutation.resetError();
    const data = new FormData(event.currentTarget);
    const name = String(data.get("name") ?? "").trim();
    if (!name || name.length > 60) {
      setValidation("Введите название длиной от 1 до 60 символов.");
      return;
    }
    setValidation(undefined);

    // вход: нет
    // выход: Promise после сохранения группы
    // назначение: создать группу или обновить её название
    void mutation.run(async function saveGroup() {
      const path = group ? GROUPS_URL + "/" + group.id : GROUPS_URL;
      await request<Group>(path, jsonRequest(group ? "PATCH" : "POST", { name }));
      onSaved(group ? "Группа переименована." : "Группа создана.");
    });
  }

  const error = validation ?? serverField(mutation.error, "name");
  return (
    <Dialog title={group ? "Переименовать группу" : "Создать группу"} busy={mutation.busy} onClose={onClose}>
      <form noValidate onSubmit={handleSubmit} className="form">
        {mutation.error && <p className="error-box" role="alert">{mutation.error.message}</p>}
        <fieldset className="field" disabled={mutation.busy}>
          <label htmlFor="name">Название группы <span aria-hidden="true">*</span></label>
          <input {...fieldAttributes("name", error)} defaultValue={group?.name} required data-initial-focus />
          <FieldError field="name" message={error} />
        </fieldset>
        <DialogActions label="Сохранить" busy={mutation.busy} onClose={onClose} />
      </form>
    </Dialog>
  );
}

type DeleteProps = {
  kind: "contact" | "group";
  entry: Contact | Group;
  onClose: () => void;
  onDeleted: () => void;
};

// вход: props — тип и запись для удаления, действия закрытия и обновления списка
// выход: диалог подтверждения удаления
// назначение: удалить запись только после явного подтверждения пользователя
export function DeleteDialog({ kind, entry, onClose, onDeleted }: DeleteProps) {
  const mutation = useMutation();
  const isGroup = kind === "group";

  // вход: event — отправка формы подтверждения
  // выход: нет
  // назначение: выполнить удаление и оставить диалог открытым при ошибке API
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    // вход: нет
    // выход: Promise после удаления записи
    // назначение: передать DELETE нужному маршруту и обновить список после успеха
    void mutation.run(async function removeEntry() {
      const baseUrl = isGroup ? GROUPS_URL : CONTACTS_URL;
      await request<void>(baseUrl + "/" + entry.id, { method: "DELETE" });
      onDeleted();
    });
  }

  return (
    <Dialog title={isGroup ? "Удалить группу?" : "Удалить контакт?"} onClose={onClose} busy={mutation.busy}>
      <form onSubmit={handleSubmit} className="form">
        <p className="muted">{isGroup ? "Группа" : "Контакт"} «{entry.name}» будет удал{isGroup ? "ена" : "ён"} из справочника.</p>
        {mutation.error && <p className="error-box" role="alert">{mutation.error.message}</p>}
        <DialogActions label="Удалить" busy={mutation.busy} onClose={onClose} destructive />
      </form>
    </Dialog>
  );
}
