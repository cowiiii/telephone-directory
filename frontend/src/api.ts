import { useEffect, useState } from "react";

export const GROUPS_URL = "/api/v1/groups";
export const CONTACTS_URL = "/api/v1/contacts";
export const REPORT_URL = "/api/v1/reports/groups";
export const PAGE_SIZE = 20;

export type Group = { id: number; name: string; created_at: string };
export type GroupList = { items: Group[]; total: number };
export type ContactInput = {
  name: string;
  phone: string;
  email: string;
  note: string | null;
  group_id: number;
};
export type Contact = ContactInput & { id: number; created_at: string; updated_at: string };
export type ContactPage = { items: Contact[]; total: number; page: number; page_size: number };
export type GroupCount = { group_id: number; group_name: string; contact_count: number };
export type Report = { total_contacts: number; groups: GroupCount[] };
export type Filters = { search: string; groupId: number | null; page: number };
type ErrorDetail = { field: string; message: string };

export class ApiError extends Error {
  // вход: message — общий текст, details — ошибки отдельных полей
  // выход: объект ошибки API
  // назначение: сохранить сообщение и привязку к полям формы
  constructor(message: string, readonly details: ErrorDetail[] = []) {
    super(message);
  }
}

// вход: filters — строка поиска, выбранная группа и страница
// выход: относительный адрес API списка контактов
// назначение: экранировать поисковый ввод средствами URLSearchParams
export function contactPageUrl({ search, groupId, page }: Filters): string {
  const query = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) });
  if (search) query.set("search", search);
  if (groupId !== null) query.set("group_id", String(groupId));
  return CONTACTS_URL + "?" + query.toString();
}

// вход: path — относительный URL, options — настройки HTTP-запроса
// выход: JSON API или undefined для HTTP 204
// назначение: выполнять запросы и переводить ошибки сети и API в сообщения интерфейса
export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError("Не удалось соединиться с сервером. Попробуйте ещё раз.");
  }

  if (response.status === 204) return undefined as T;
  let payload;
  try {
    payload = await response.json();
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError("Сервис временно недоступен. Попробуйте ещё раз.");
  }
  if (!response.ok) {
    throw new ApiError(payload?.error?.message ?? "Не удалось выполнить запрос.", payload?.error?.details);
  }
  return payload as T;
}

// вход: method — POST или PATCH, body — данные формы
// выход: настройки запроса с JSON
// назначение: отправить данные формы в формате, который ожидает API
export function jsonRequest(method: "POST" | "PATCH", body: object): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

// вход: error — ошибка запроса
// выход: сообщение для пользователя
// назначение: показать данные API или общий текст без технических подробностей
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Произошла ошибка. Попробуйте ещё раз.";
}

type LoadResult<T> = { path: string; revision: number; data: T | null; error: string | null };

// вход: path — относительный адрес API
// выход: данные, ошибка, признак загрузки и повторный запрос
// назначение: загрузить текущие данные, отменяя запросы для предыдущего экрана или фильтра
export function useApi<T>(path: string) {
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<LoadResult<T> | null>(null);

  // вход: нет
  // выход: функция отмены запроса
  // назначение: синхронизировать загрузку с адресом и номером обновления
  useEffect(function loadPath() {
    const controller = new AbortController();

    // вход: нет
    // выход: Promise после завершения запроса
    // назначение: сохранить результат только пока запрос относится к текущему экрану
    async function load() {
      try {
        const data = await request<T>(path, { signal: controller.signal });
        if (!controller.signal.aborted) setResult({ path, revision, data, error: null });
      } catch (error) {
        if (!controller.signal.aborted) setResult({ path, revision, data: null, error: errorMessage(error) });
      }
    }

    void load();
    return controller.abort.bind(controller);
  }, [path, revision]);

  // вход: нет
  // выход: нет
  // назначение: заново загрузить данные по тому же адресу
  function reload() {
    // вход: current — номер предыдущей загрузки
    // выход: номер новой загрузки
    // назначение: учесть каждое обновление, даже когда события пришли подряд
    setRevision(function nextRevision(current) {
      return current + 1;
    });
  }

  // Результат от старого фильтра не показываем, даже когда новый запрос ещё не запущен.
  const current = result?.path === path && result.revision === revision ? result : null;
  return { data: current?.data ?? null, error: current?.error ?? null, loading: current === null, reload };
}

// вход: нет
// выход: состояние отправки, ошибка и функции управления запросом
// назначение: удерживать диалог открытым при сбое запроса
export function useMutation() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  // вход: нет
  // выход: нет
  // назначение: очистить предыдущую ошибку перед повторной проверкой формы
  function resetError() {
    setError(null);
  }

  // вход: action — операция формы с запросом API
  // выход: Promise после завершения операции
  // назначение: заблокировать повторную отправку и сохранить ошибку
  async function run(action: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (error) {
      setError(error instanceof ApiError ? error : new ApiError(errorMessage(error)));
    } finally {
      setBusy(false);
    }
  }

  return { busy, error, resetError, run };
}
