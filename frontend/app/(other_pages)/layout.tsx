import getCurrentUserServerReq from '@/api/requests/user/get_current_user/server/get_current_user.req';
import { AntdRegistry } from '@ant-design/nextjs-registry';
import type { Metadata } from 'next';
import { Geist, Geist_Mono } from 'next/font/google';

import SideMenu from '../../components/layout/menu';
import AppHeader from './AppHeader';
import TaskLoadingProvider from './TaskLoadingContext';
import { Providers } from '../providers';
import './globals.css';

const geistSans = Geist({
	variable: '--font-geist-sans',
	subsets: ['latin']
});

const geistMono = Geist_Mono({
	variable: '--font-geist-mono',
	subsets: ['latin']
});

export const metadata: Metadata = {
	title: 'TaskFlow',
	description: 'Таск-трекер для фрилансеров'
};

export default async function RootLayout({ children }: LayoutProps<'/'>) {
	const currentUser = await getCurrentUserServerReq();
	return (
		<html
			lang="en"
			className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
		>
			<body className="grid min-h-full">
				<Providers
					key={`${currentUser.tenant_id}:${currentUser.user_id}:${currentUser.role}`}
				>
					<AntdRegistry>
						<TaskLoadingProvider>
							<SideMenu role={currentUser.role} tenantSlug={currentUser.tenant_slug} header={<AppHeader />}>{children}</SideMenu>
						</TaskLoadingProvider>
					</AntdRegistry>
				</Providers>
			</body>
		</html>
	);
}
