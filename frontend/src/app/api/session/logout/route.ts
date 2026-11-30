import { NextResponse } from "next/server";
import { AUTH_COOKIE_NAME, isSecureCookie } from "@/lib/server-backend";

export async function POST() {
  const response = NextResponse.json({ status: "keluar" }, { status: 200 });
  response.cookies.set({
    name: AUTH_COOKIE_NAME,
    value: "",
    httpOnly: true,
    sameSite: "lax",
    secure: isSecureCookie(),
    path: "/",
    maxAge: 0,
  });
  return response;
}
