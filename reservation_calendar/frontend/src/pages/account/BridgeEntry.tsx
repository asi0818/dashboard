import { useEffect } from 'react';
import { useNavigate } from '@tanstack/react-router';

export default function BridgeEntry() {
    const navigate = useNavigate();

    useEffect(() => {
        const params = new URLSearchParams(window.location.search);
        const token = params.get('token');
        
        // If token is in URL, save it and redirect
        if (token) {
            console.log('BridgeEntry: Saving new token');
            localStorage.setItem('auth_token', token);
            // Use window.location for hard redirect to ensure clean state
            window.location.href = '/';
            return;
        }
        
        // If no token in URL but already have one, go home
        const existingToken = localStorage.getItem('auth_token');
        if (existingToken) {
            console.log('BridgeEntry: Token exists, redirecting to home');
            window.location.href = '/';
            return;
        }
        
        // No token at all - error
        console.log('BridgeEntry: No token found');
        window.location.href = '/login';
    }, []);

    return (
        <div className="flex items-center justify-center min-h-screen">
            <div className="text-center">
                <h2 className="text-xl font-semibold mb-2">접속 중...</h2>
                <p className="text-gray-500">예약 시스템으로 연결하고 있습니다.</p>
            </div>
        </div>
    );
}
