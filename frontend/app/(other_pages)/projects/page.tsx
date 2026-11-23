import getProjectsServerReq from '@/api/requests/project/get_projects/server/req';
import { currentTime } from '@/api/utils/currentTime';
import { ProjectsView } from '@/components/ui/project/widgets/ProjectsView';
import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { visibleTasks } from '@/utils/visibleTasks';

export default async function ProjectsPage() {
	const projects = await getProjectsServerReq();
	const user = await getCurrentUserServerReq();
	const visibleProjects = projects.map((project) => ({
		...project,
		tasks: visibleTasks(project.tasks, user.role)
	}));
	return <ProjectsView projects={visibleProjects} now={currentTime()} />;
}
