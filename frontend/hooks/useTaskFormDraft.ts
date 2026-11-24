import { useCallback, useEffect, useRef } from 'react';
import type { UseFormReturn } from 'react-hook-form';
import type EditTaskFormData from '@/components/ui/task/features/EditTaskForm/EditTaskFormData.interface';

const MAX_AGE = 7 * 24 * 60 * 60 * 1000;

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/**
 * Восстанавливает поля из локального черновика; возвращает null для устаревших
 * или несовместимых данных. Ошибку синтаксиса JSON обрабатывает вызывающий код.
 */
function readValues(raw: string): EditTaskFormData | null {
	// Шаг 1. Считаем содержимое localStorage недоверенным: JSON мог быть изменён вручную.
	const draft: unknown = JSON.parse(raw);

	// Шаг 2. Отбрасываем повреждённую оболочку и черновики с истёкшим сроком хранения.
	if (
		!isRecord(draft) ||
		typeof draft.savedAt !== 'number' ||
		Date.now() - draft.savedAt > MAX_AGE ||
		!isRecord(draft.values)
	) {
		return null;
	}

	// Шаг 3. Проверяем текст и значения справочников до передачи данных в контролы формы.
	const v = draft.values;
	if (
		typeof v.title !== 'string' ||
		!['OPEN', 'BACKLOG', 'IN_PROGRESS', 'DONE', undefined].includes(
			v.status as string
		) ||
		!['low', 'medium', 'high', 'critical'].includes(v.priority as string)
	) {
		return null;
	}
	for (const field of ['description'] as const) {
		if (v[field] !== undefined && typeof v[field] !== 'string') {
			return null;
		}
	}

	// Шаг 4. Не допускаем некорректные суммы в расчёты; null допустим при очистке поля.
	for (const field of ['hours', 'budget']) {
		const amounts = v[field];
		if (
			!isRecord(amounts) ||
			Object.values(amounts).some(
				(n) => n !== null && (typeof n !== 'number' || !Number.isFinite(n))
			)
		) {
			return null;
		}
	}

	// Шаг 5. Проверяем коллекции и необязательные поля, которые могут отсутствовать в черновике.
	for (const field of ['tags', 'task_images']) {
		if (
			v[field] !== undefined &&
			(!Array.isArray(v[field]) ||
				v[field].some((s: unknown) => typeof s !== 'string'))
		) {
			return null;
		}
	}
	if (
		v.project_id != null &&
		(typeof v.project_id !== 'number' || !Number.isSafeInteger(v.project_id))
	) {
		return null;
	}
	if (
		v.note !== undefined &&
		(!isRecord(v.note) ||
			!['info', 'danger'].includes(v.note.kind as string) ||
			typeof v.note.label !== 'string' ||
			typeof v.note.text !== 'string')
	) {
		return null;
	}

	// Шаг 6. JSON хранит дату строкой: проверяем её перед восстановлением Date для DatePicker.
	if (
		v.due_date !== null &&
		(typeof v.due_date !== 'string' || !Number.isFinite(Date.parse(v.due_date)))
	) {
		return null;
	}
	return {
		...v,
		due_date: v.due_date === null ? null : new Date(v.due_date as string)
	} as unknown as EditTaskFormData;
}

/** Restores and stores task fields locally; unavailable storage never blocks editing. */
export function useTaskFormDraft(
	form: UseFormReturn<EditTaskFormData>,
	draftKey?: string
) {
	const key = draftKey ? `taskflow:draft:v1:${draftKey}` : undefined;
	const baseline = useRef(JSON.stringify(form.getValues()));
	const { reset, getValues, subscribe } = form;
	useEffect(() => {
		if (!key) {
			return undefined;
		}
		try {
			const raw = localStorage.getItem(key);
			if (raw) {
				const values = readValues(raw);
				if (values) {
					reset(values);
				} else {
					localStorage.removeItem(key);
				}
			}
		} catch {
			/* Storage can be disabled or contain an interrupted write. */
		}
		return subscribe({
			formState: { values: true },
			callback: ({ values }) => {
				try {
					if (JSON.stringify(values) === baseline.current) {
						localStorage.removeItem(key);
						return;
					}
					localStorage.setItem(
						key,
						JSON.stringify({ savedAt: Date.now(), values })
					);
				} catch {
					/* Quota errors must not prevent manual saving. */
				}
			}
		});
	}, [key, reset, getValues, subscribe]);
	return useCallback(
		(savedValues: EditTaskFormData) => {
			baseline.current = JSON.stringify(savedValues);
			if (key) {
				try {
					if (JSON.stringify(getValues()) === baseline.current) {
						localStorage.removeItem(key);
					} else {
						localStorage.setItem(
							key,
							JSON.stringify({ savedAt: Date.now(), values: getValues() })
						);
					}
				} catch {
					/* Manual saving has already succeeded. */
				}
			}
		},
		[key, getValues]
	);
}
