'use client';
import { TenantRole } from '@/api/types/user.types';
import { logoutAction } from '@/app/login/api/actions';
import './responsive.css';
import styles from './index.module.css';
import cn from 'classnames';
import { LogoutOutlined, MenuOutlined } from '@ant-design/icons';
import type { MenuProps } from 'antd';
import { Button, Drawer, Layout, Menu, theme, Typography } from 'antd';
import { usePathname } from 'next/navigation';
import { useEffect, useMemo, useState } from 'react';
import { buildMenuItems, buildSelection } from './helper/builders';
import { NAV_ITEMS } from './nav_items_content';
import DeadlineNotifications from '@/components/ui/task/features/DeadlineNotifications';

const { Header, Sider, Content } = Layout;
const { Text } = Typography;

const DRAWER_WIDTH = 240;
const MOBILE_BREAKPOINT = 576; // совпадает с sm в antd

export default function SideMenu({
	children,
	role,
	tenantSlug
}: {
	children: React.ReactNode;
	role: TenantRole;
	tenantSlug: string;
}) {
	const pathname = usePathname();
	const [mobileOpen, setMobileOpen] = useState(false);

	const {
		token: { colorBgContainer, borderRadiusLG }
	} = theme.useToken();

	const closeMobile = () => setMobileOpen(false);

	const navItems = useMemo(
		() =>
			NAV_ITEMS.map((item) => ({
				...item,
				children: item.children?.filter(
					(child) =>
						!['settings-password', 'settings-knowledge'].includes(child.id) || role === TenantRole.OWNER
				)
			})),
		[role]
	);
	const menuItems: MenuProps['items'] = useMemo(
		() => buildMenuItems(navItems),
		[navItems]
	);

	const { selectedKeys, openKeys } = useMemo(
		() => buildSelection(navItems, pathname),
		[navItems, pathname]
	);

	const [menuState, setMenuState] = useState({ pathname, keys: openKeys });
	let controlledOpenKeys = menuState.keys;
	if (menuState.pathname !== pathname) {
		controlledOpenKeys = Array.from(new Set([...menuState.keys, ...openKeys]));
		setMenuState({ pathname, keys: controlledOpenKeys });
	}
	const setControlledOpenKeys = (keys: string[]) =>
		setMenuState({ pathname, keys });

	// Закрываем drawer при переходе на десктоп
	useEffect(() => {
		const mq = window.matchMedia(`(min-width: ${MOBILE_BREAKPOINT}px)`);
		const handle = (e: MediaQueryListEvent) => {
			if (e.matches) {
				setMobileOpen(false);
			}
		};
		mq.addEventListener('change', handle);
		return () => mq.removeEventListener('change', handle);
	}, []);

	const drawerContent = (
		<div className={styles.drawerContent}>
			<div className={styles.drawerTitle}>TaskFlow</div>

			<Menu
				mode="inline"
				items={menuItems}
				selectedKeys={selectedKeys}
				openKeys={controlledOpenKeys}
				onOpenChange={setControlledOpenKeys}
				onClick={closeMobile}
				className={styles.navigation}
			/>

			<div className={styles.companySection}>
				<div
					className={styles.companyCard}
					style={{ borderRadius: borderRadiusLG, background: colorBgContainer }}
				>
					<Text type="secondary" className={styles.companyLabel}>
						Компания
					</Text>
					<div className={styles.companyName}>{tenantSlug}</div>
					<form action={logoutAction}>
						<Button
							htmlType="submit"
							type="primary"
							size="small"
							block
							icon={<LogoutOutlined />}
							className={styles.logoutButton}
						>
							Выход
						</Button>
					</form>
				</div>
			</div>
		</div>
	);

	return (
		<Layout className={styles.shell}>
			{/* Мобильный хедер — скрыт на десктопе через CSS */}
			<Header
				className={cn('side-menu-header', styles.mobileHeader)}
				style={{ background: colorBgContainer }}
			>
				<Button
					type="text"
					icon={<MenuOutlined />}
					onClick={() => setMobileOpen(true)}
					className={styles.menuButton}
					aria-label="OPEN menu"
				/>
				<span className={styles.brandName}>TaskFlow</span>
			</Header>

			{/* Мобильный Drawer */}
			<Drawer
				placement="left"
				open={mobileOpen}
				onClose={closeMobile}
				classNames={{ body: styles.drawerBody }}
				size={DRAWER_WIDTH}
			>
				{drawerContent}
			</Drawer>

			{/* Десктопный Sider — скрыт на мобилке через CSS */}
			<Sider
				className={cn('side-menu-sider', styles.sidebar)}
				width={DRAWER_WIDTH}
				theme="light"
			>
				{drawerContent}
			</Sider>

			<Layout className={cn('side-menu-content', styles.mainLayout)}>
				<div className="side-menu-mobile-spacer" />
				<Content className={styles.mainContent}>
					<DeadlineNotifications />
					{children}
				</Content>
			</Layout>
		</Layout>
	);
}
