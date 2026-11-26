'use client';

import { ConfigProvider, theme } from 'antd';
import ruRU from 'antd/locale/ru_RU';
import { useSyncExternalStore, type ReactNode } from 'react';

const query = '(prefers-color-scheme: dark)';
const subscribe = (callback: () => void) => {
	const media = window.matchMedia(query);
	media.addEventListener('change', callback);
	return () => media.removeEventListener('change', callback);
};
const getSnapshot = () => window.matchMedia(query).matches;
const getServerSnapshot = () => false;

/** Scope Ant Design tokens and the system theme to the public invitation. */
export default function InvitationTheme({ children }: { children: ReactNode }) {
	const dark = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
	return (
		<ConfigProvider
			locale={ruRU}
			theme={{
				algorithm: dark ? theme.darkAlgorithm : theme.defaultAlgorithm,
				token: {
					colorPrimary: dark ? '#b8b2ff' : '#4947bb',
					borderRadius: 8,
					controlHeight: 48,
					fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif'
				},
				components: {
					Button: {
						primaryColor: '#ffffff',
						colorPrimary: '#4947bb',
						colorPrimaryHover: '#5b57cf',
						colorPrimaryActive: '#3e3aa3'
					}
				}
			}}
		>
			{children}
		</ConfigProvider>
	);
}
