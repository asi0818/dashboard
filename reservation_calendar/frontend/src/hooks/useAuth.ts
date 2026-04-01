import { useQuery } from '@tanstack/react-query';
import { httpClient } from '~/libs/httpClient';

interface User {
  id: string;
  name: string;
  email: string;
  // Add other user properties as needed
}

export function useAuth() {
    return useQuery<User>({
        queryKey: ['auth'],
        queryFn: async () => {
            const data = await httpClient<User>(`/account/@me`);
            return data;
        },
        retry: false,
    });
}
