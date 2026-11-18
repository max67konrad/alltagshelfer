interface ServerPushConfig {enabled:boolean;public_key:string;devices:number}
const call = async <T>(url: string, method = 'GET', body?: unknown): Promise<T> => {
  const response = await fetch('/api/push'+url,{method,credentials:'same-origin',headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined})
  if(!response.ok) {const data = await response.json().catch(()=>({}));throw new Error(typeof data.detail==='string'?data.detail:`Fehler ${response.status}`)}
  return response.json() as Promise<T>
}
export const pushConfig = () => call<ServerPushConfig>('/config')
export const pushTest = () => call<{ok:boolean;sent:number}>('/test','POST')
function urlBase64ToUint8Array(base64: string): Uint8Array<ArrayBuffer> {
  const padding='='.repeat((4-base64.length%4)%4)
  const raw=atob((base64+padding).replace(/-/g,'+').replace(/_/g,'/'))
  const output = new Uint8Array(raw.length)
  for(let i=0;i<raw.length;i++) output[i]=raw.charCodeAt(i)
  return output
}
function subscriptionData(s:PushSubscription){const data=s.toJSON();return {endpoint:data.endpoint,keys:{p256dh:data.keys?.p256dh,auth:data.keys?.auth}}}
export function pushSupported():boolean{return 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window}
export function isStandalone():boolean {return window.matchMedia('(display-mode: standalone)').matches || !!(navigator as Navigator & {standalone?: boolean}).standalone}
export async function enablePush(publicKey: string):Promise<void>{
  if(!pushSupported())throw new Error('Web Push wird auf diesem Gerät nicht unterstützt.')
  // User gesture: caller invokes directly from a button click.
  const permission = await Notification.requestPermission()
  if(permission!=='granted')throw new Error('Mitteilungen wurden nicht erlaubt.')
  const reg=await navigator.serviceWorker.ready
  const existing=await reg.pushManager.getSubscription()
  const sub=existing??await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:urlBase64ToUint8Array(publicKey)})
  await call('/subscribe','POST',subscriptionData(sub))
}
export async function disablePush():Promise<void>{
  const reg=await navigator.serviceWorker.ready
  const sub=await reg.pushManager.getSubscription()
  if(sub){await call('/unsubscribe','POST',subscriptionData(sub));await sub.unsubscribe()}
}
