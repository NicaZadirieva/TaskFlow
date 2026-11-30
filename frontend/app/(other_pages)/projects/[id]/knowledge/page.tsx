import Link from 'next/link';
import { notFound } from 'next/navigation';
import getProject from '@/api/requests/project/get_project/server/req';
import getCurrentUser from '@/api/requests/user/get_current_user/server/get_current_user.req';
import RequestError from '@/api/utils/error';
import ProjectKnowledge from '@/components/ui/knowledge/widgets/ProjectKnowledge';

/** Open the project knowledge base, optionally in the context of an assigned task. */
export default async function KnowledgePage({ params, searchParams }: {
	params: Promise<{ id: string }>;
	searchParams: Promise<{ task?: string }>;
}) {
	const { id } = await params;
	const projectId = Number(id);
	if (!Number.isSafeInteger(projectId) || projectId <= 0) { notFound() }
	const project = await getProject(String(projectId)).catch((error: unknown) => {
		if (error instanceof RequestError && error.statusCode === 404) { notFound() }
		throw error;
	});
	const user = await getCurrentUser();
	const search = await searchParams;
	const taskId = Number(search.task);
	const linkedTask = project.tasks.find((task) => task.id === taskId);
	return <main>
		<Link href={`/projects/${projectId}`}>К проекту «{project.name}»</Link>
		{linkedTask && <p><Link href={`/task/${linkedTask.id}`}>К задаче «{linkedTask.title}»</Link></p>}
		<ProjectKnowledge projectId={projectId} userId={user.user_id} role={user.role} taskId={linkedTask?.id} />
	</main>;
}
