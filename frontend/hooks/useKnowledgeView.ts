import { useMutation, useQueryClient } from '@tanstack/react-query';
import markKnowledgeViewed from '@/api/requests/knowledge/mark_viewed/client/req';

/** Persist the current user's view and refresh all project knowledge lists. */
export default function useKnowledgeView(projectId: number) {
	const client = useQueryClient();
	return useMutation({ mutationFn: (id: number) => markKnowledgeViewed(projectId, id), onSuccess: async () => {
		await Promise.all([client.invalidateQueries({ queryKey: ['knowledge', projectId] }), client.invalidateQueries({ queryKey: ['knowledge-events'] })]);
	} });
}
