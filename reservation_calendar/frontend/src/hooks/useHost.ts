import { useQuery } from '@tanstack/react-query';
import { httpClient } from '~/libs/httpClient';
import { User } from '~/types/user';

export function useHosts() {
    return useQuery<User[]>({
        queryKey: ['hosts'],
        queryFn: async () => {
            const response = await httpClient<User[]>(`/account/hosts`);
            if (!response) {
                throw new Error('Failed to fetch hosts');
            }
            return response;
        },
        retry: false,
    });
}

