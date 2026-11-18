import IdeasApp from '../IdeasApp'


export function IdeasPage() {
  return (
    <IdeasApp
      pageTitle="Ideen"
      listBasePath="/ideas"
    />
  )
}


export function InboxPage() {
  return (
    <IdeasApp
      pageTitle="Inbox"
      filterStatus="inbox"
      listBasePath="/ideas/inbox"
    />
  )
}


export function FavoriteIdeasPage() {
  return (
    <IdeasApp
      pageTitle="Favoriten"
      filterFavorite
      listBasePath="/ideas/favorites"
    />
  )
}


export function ArchiveIdeasPage() {
  return (
    <IdeasApp
      pageTitle="Archiv"
      filterStatus="archived"
      listBasePath="/ideas/archive"
    />
  )
}
