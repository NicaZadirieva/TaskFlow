import { useRouter } from 'next/navigation';
import { useMutation, useQueryClient } from '@tanstack/react-query';

/** Save a knowledge change and reload the project base after success. */
export default function useKnowledgeAction<T>(projectId: number, action: (input: T) => Promise<unknown>) {
	const client = useQueryClient();
	const router = useRouter();
	return useMutation({ mutationFn: action, onSuccess: async () => {
		await Promise.all([client.invalidateQueries({ queryKey: ['knowledge', projectId] }), client.invalidateQueries({ queryKey: ['knowledge-notifications'] }), client.invalidateQueries({ queryKey: ['knowledge-events'] }), client.invalidateQueries({ queryKey: ['knowledge-activity', projectId] }), client.invalidateQueries({ queryKey: ['tasks'] })]);
		router.refresh();
	} });
}
