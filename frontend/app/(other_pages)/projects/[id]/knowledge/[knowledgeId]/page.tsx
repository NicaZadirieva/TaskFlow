import { notFound } from 'next/navigation';
import getProject from '@/api/requests/project/get_project/server/req';
import getCurrentUser from '@/api/requests/user/get_current_user/server/get_current_user.req';
import RequestError from '@/api/utils/error';
import KnowledgeDetail from '@/components/ui/knowledge/widgets/KnowledgeDetail';

/** Open a single knowledge entry within its project knowledge base. */
export default async function KnowledgeDetailPage({ params }: { params: Promise<{ id: string; knowledgeId: string }> }) {
	const { id, knowledgeId: knowledgeIdValue } = await params;
	const projectId = Number(id);
	const knowledgeId = Number(knowledgeIdValue);
	if (!Number.isSafeInteger(projectId) || projectId <= 0 || !Number.isSafeInteger(knowledgeId) || knowledgeId <= 0) { notFound() }
	const project = await getProject(String(projectId)).catch((error: unknown) => {
		if (error instanceof RequestError && error.statusCode === 404) { notFound() }
		throw error;
	});
	const user = await getCurrentUser();
	return <main><h1>{project.name}: знание</h1><KnowledgeDetail context={{ projectId, userId: user.user_id, role: user.role }} knowledgeId={knowledgeId} /></main>;
}
