import { useQuery } from '@tanstack/react-query';
import { httpClient } from '~/libs/httpClient';

interface UserOrg {
    orgCode: string | null;
    orgName: string | null;
}

interface Department {
    code: string;
    name: string;
}

export function useUserOrg() {
    return useQuery<UserOrg>({
        queryKey: ['userOrg'],
        queryFn: async () => {
            const data: UserOrg = await httpClient('/user-org');
            return data;
        },
    });
}

export function useDepartments() {
    return useQuery<Department[]>({
        queryKey: ['departments'],
        queryFn: async () => {
            const data: Department[] = await httpClient('/departments');
            return data;
        },
    });
}
