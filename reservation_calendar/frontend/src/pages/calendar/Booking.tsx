import { Link, useParams, useNavigate } from "@tanstack/react-router";
import { useEffect } from "react";
import { Button } from "~/components/button";
import { useBooking, useCancelBooking } from "~/hooks/useBookings";
import clsx from 'clsx';

const API_URL = import.meta.env.VITE_API_URL || 'https://www.aqup.kr:8000';

export default function Booking() {
    const navigate = useNavigate();
    const { id } = useParams({ from: '/booking/$id' });
    const { data: booking, isLoading, error } = useBooking(id);
    const { mutate: cancelBooking, isPending: isCanceling } = useCancelBooking();

    const handleCancel = () => {
        if (confirm("정말로 예약을 취소하시겠습니까?")) {
            cancelBooking(Number(id), {
                onSuccess: () => {
                   alert("예약이 취소되었습니다.");
                   navigate({ to: '/my-bookings' });
                },
                onError: (err) => {
                    alert(`취소 실패: ${err.message}`);
                }
            });
        }
    };

    if (!booking && isLoading) {
        return (
            <div className="w-screen min-h-screen bg-white flex items-center justify-center">
                <div className="text-gray-400">예약 정보를 불러오는 중...</div>
            </div>
        );
    }

    if (error || !booking) {
        return (
            <div className="w-screen min-h-screen bg-white flex items-center justify-center">
                <div className="text-red-500">예약 정보를 찾을 수 없습니다.</div>
            </div>
        );
    }

    const when = new Date(booking.when);
    const dateStr = `${when.getFullYear()}년 ${when.getMonth() + 1}월 ${when.getDate()}일`;
    const timeStr = `${booking.timeSlot.startTime.slice(0, 5)} - ${booking.timeSlot.endTime.slice(0, 5)}`;

    return (
        <div className="w-screen min-h-screen bg-white flex items-center justify-center p-8">
            <div className="bg-white rounded-2xl shadow-2xl border border-gray-200 w-full min-h-[600px] flex flex-row max-w-5xl overflow-hidden">
                {/* Left Sidebar */}
                <div className="w-1/3 p-8 flex flex-col bg-white border-r">
                    <Link 
                        to='/my-bookings' 
                        className="mb-8 w-10 h-10 flex items-center justify-center rounded-full hover:bg-gray-100 border border-gray-200 text-gray-600 transition-colors"
                    >
                        ←
                    </Link>
                    
                    <div className="mb-2 text-gray-500 font-medium">HOST</div>
                    <h1 className="text-2xl font-bold text-gray-900 mb-6">
                        {booking.host?.displayName || 'Simulator'}
                    </h1>
                    
                    <div className="flex flex-col gap-4 text-gray-600">
                        <p className="text-sm text-gray-400">
                            예약 상세 정보 확인 및 취소가 가능합니다.
                        </p>
                    </div>
                </div>

                {/* Right Content */}
                <div className="w-2/3 p-8 flex flex-col relative bg-gray-50">
                    <div className="mb-8">
                         <span className="inline-block px-3 py-1 rounded-full text-xs font-bold bg-blue-100 text-blue-800 mb-4">
                            예약 상세
                        </span>
                        <h2 className="text-3xl font-bold text-gray-900 mb-2">{booking.topic}</h2>
                        <div className="flex items-center text-gray-500 font-medium text-lg">
                            <span className="mr-3">{dateStr}</span>
                            <span className="text-gray-300">|</span>
                            <span className="ml-3">{timeStr}</span>
                        </div>
                    </div>

                    <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm mb-8">
                        <h3 className="text-sm font-bold text-gray-400 uppercase mb-2">Description</h3>
                        <p className="text-gray-700 whitespace-pre-wrap leading-relaxed">
                            {booking.description || "작성된 설명이 없습니다."}
                        </p>
                    </div>

                    <div className="mt-auto flex justify-end">
                        <Button 
                            type="button" 
                            variant="danger" 
                            className={clsx(
                                "whitespace-nowrap px-6 py-3 bg-red-500 hover:bg-red-600 text-white rounded-xl font-bold transition-all",
                                isCanceling && "opacity-50 cursor-not-allowed"
                            )}
                            disabled={isCanceling}
                            onClick={handleCancel}
                        >
                            {isCanceling ? '취소 처리 중...' : '예약 취소'}
                        </Button>
                    </div>
                </div>
            </div>
        </div>
    );
}
