import { NextResponse } from "next/server";
import {
  AUTH_COOKIE_NAME,
  getBackendApiUrl,
  isSecureCookie,
} from "@/lib/server-backend";

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const backendRes = await fetch(`${getBackendApiUrl()}/api/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });

    const data = await backendRes.json();
    if (!backendRes.ok) {
      return NextResponse.json(data, { status: backendRes.status });
    }

    const token: string | undefined = data.access_token;
    if (!token) {
      return NextResponse.json(
        { error: "Token autentikasi tidak diterima dari server." },
        { status: 502 }
      );
    }

    const response = NextResponse.json({ user: data.user }, { status: 200 });
    response.cookies.set({
      name: AUTH_COOKIE_NAME,
      value: token,
      httpOnly: true,
      sameSite: "lax",
      secure: isSecureCookie(),
      path: "/",
      maxAge: 60 * 60 * 12,
    });
    return response;
  } catch {
    return NextResponse.json(
      {
        error:
          "Tidak dapat terhubung ke server backend. Pastikan backend Flask sedang berjalan.",
      },
      { status: 502 }
    );
  }
}
