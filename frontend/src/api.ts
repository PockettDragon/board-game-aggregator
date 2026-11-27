import WebApp from "@twa-dev/sdk";
import type { Club, Game, Profile, PublicUser } from "./types";
const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
function authHeaders(): Record<string,string> {
  return WebApp.initData ? {"X-Telegram-Init-Data": WebApp.initData} : {"X-Dev-User-Id": import.meta.env.VITE_DEV_USER_ID || "100001"};
}
async function request<T>(path:string, init:RequestInit={}):Promise<T> {
  const response = await fetch(API_URL + path, { ...init, headers:{"Content-Type":"application/json",...authHeaders(),...(init.headers || {})} });
  if (!response.ok) {
    let message = "Не удалось выполнить запрос";
    try { const body = await response.json(); message = body.detail || message; } catch { /* Response may be empty. */ }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
export const api = {
  me:()=>request<Profile>("/api/me"),
  saveProfile:(payload:object)=>request<Profile>("/api/me",{method:"PUT",body:JSON.stringify(payload)}),
  games:(city="",type="")=>{const p=new URLSearchParams();if(city)p.set("city",city);if(type)p.set("game_type",type);return request<Game[]>("/api/games"+(p.size?"?"+p.toString():""));},
  createGame:(payload:object)=>request<Game>("/api/games",{method:"POST",body:JSON.stringify(payload)}),
  join:(id:number)=>request<{status:string}>("/api/games/"+id+"/registrations",{method:"POST"}),
  leave:(id:number)=>request<{status:string}>("/api/games/"+id+"/registrations",{method:"DELETE"}),
  clubs:()=>request<Club[]>("/api/clubs"),
  users:(city="")=>request<PublicUser[]>("/api/users"+(city?"?city="+encodeURIComponent(city):"")),
};
