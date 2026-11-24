import { act, renderHook } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { useForm } from 'react-hook-form';
import { useTaskFormDraft } from '@/hooks/useTaskFormDraft';
import type EditTaskFormData from '@/components/ui/task/features/EditTaskForm/EditTaskFormData.interface';
const defaults: EditTaskFormData = {
	title: '',
	status: 'OPEN',
	priority: 'medium',
	hours: { fact: 0, planned: 0 },
	budget: { fact: 0, planned: 0 },
	due_date: null
};
function useDraft(key?: string) {
	const form = useForm<EditTaskFormData>({ defaultValues: defaults });
	const clear = useTaskFormDraft(form, key);
	return { form, clear };
}
afterEach(() => {
	localStorage.clear();
	vi.restoreAllMocks();
});
it('restores latest fields and dates, isolates users, and clears after saving', () => {
	const first = renderHook(() => useDraft('tenant:user:task'));
	act(() => {
		first.result.current.form.setValue('title', 'Черновик');
		first.result.current.form.setValue(
			'due_date',
			new Date('2026-12-01T00:00:00Z')
		);
	});
	first.unmount();
	expect(
		renderHook(() => useDraft('other:user:task')).result.current.form.getValues(
			'title'
		)
	).toBe('');
	expect(
		renderHook(() => useDraft()).result.current.form.getValues('title')
	).toBe('');
	const second = renderHook(() => useDraft('tenant:user:task'));
	expect(second.result.current.form.getValues('title')).toBe('Черновик');
	expect(second.result.current.form.getValues('due_date')).toEqual(
		new Date('2026-12-01T00:00:00Z')
	);
	act(() =>
		second.result.current.clear(second.result.current.form.getValues())
	);
	second.unmount();
	expect(
		renderHook(() =>
			useDraft('tenant:user:task')
		).result.current.form.getValues('title')
	).toBe('');
});
it('ignores damaged, invalid and expired data', () => {
	for (const raw of [
		'{',
		JSON.stringify({
			savedAt: Date.now(),
			values: { ...defaults, due_date: 'invalid' }
		}),
		JSON.stringify({ savedAt: 0, values: defaults })
	]) {
		localStorage.setItem('taskflow:draft:v1:key', raw);
		const hook = renderHook(() => useDraft('key'));
		expect(hook.result.current.form.getValues('title')).toBe('');
		hook.unmount();
	}
});
it('continues editing when storage is unavailable', () => {
	vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
		throw new Error('Quota');
	});
	const hook = renderHook(() => useDraft('key'));
	act(() => hook.result.current.form.setValue('title', 'Still editable'));
	expect(hook.result.current.form.getValues('title')).toBe('Still editable');
});

it('keeps edits made while a save is pending', () => {
	const hook = renderHook(() => useDraft('key'));
	act(() => hook.result.current.form.setValue('title', 'Submitted'));
	const submitted = structuredClone(hook.result.current.form.getValues());
	act(() => hook.result.current.form.setValue('title', 'New edits'));
	act(() => hook.result.current.clear(submitted));
	hook.unmount();
	expect(
		renderHook(() => useDraft('key')).result.current.form.getValues('title')
	).toBe('New edits');
});
