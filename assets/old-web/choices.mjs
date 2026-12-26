// Count each experience once per document. Track its years and cities
// independently, so trying another year never adds an experience open.
export function newChoices(send) {
  const seen = new Set()
  return (experience, year, city) => {
    if (!['explorer', 'canada', 'evening'].includes(experience)) return
    const add = key => {
      if (seen.has(key)) return false
      seen.add(key)
      return true
    }
    const event = {experience}
    if (add(experience)) event.open = true
    const first = experience === 'evening' ? 1984 : 1948
    if (Number.isInteger(year) && year >= first && year <= 2026) {
      if (add(experience + year)) event.year = year
      // Only IDs from a resolved city option are eligible. Area codes,
      // free-text filters and the raw URL never enter the counter.
      if (experience !== 'explorer' && (experience !== 'canada' || year >= 1986) &&
          typeof city === 'string' && /^city[a-z0-9]{3,70}$/.test(city) &&
          add(experience + city)) event.city = city
    }
    if (event.open || event.year || event.city) send(event)
  }
}

const count = newChoices(event => {
  try { window.coolcodeOldWebChoice?.(event) } catch { /* The experience works offline too. */ }
})

let ready = false, pending, timer
function settle() {
  clearTimeout(timer)
  if (!ready || !pending || document.hidden || document.prerendering) return
  timer = setTimeout(() => {
    if (!pending || document.hidden || document.prerendering) return
    count(...pending)
    pending = null
  }, 450)
}

// Keep just the most recent settled selection. Fast changes with the arrow
// keys and dragging the timeline should count only the final choice.
export function choose(experience, year, city) {
  pending = [experience, year, city]
  settle()
}

let first = true, preset = false, skip, useCity, surprise
export function initChoices() {
  const enable = () => {
    ready = true
    settle()
  }
  if (document.readyState === 'complete') enable()
  else document.addEventListener('DOMContentLoaded', enable, {once:true})
  document.addEventListener('visibilitychange', settle)
  document.addEventListener('prerenderingchange', settle)
  window.addEventListener('pagehide', () => { pending = null; clearTimeout(timer) })
  document.addEventListener('click', event => {
    // These links name a city. The ordinary year controls and the return
    // link to Canada by Year can silently carry a suggested city along.
    const link = event.target.closest?.('a[href^="#"]')
    preset = !event.ctrlKey && !event.metaKey && !event.shiftKey &&
      !!link?.matches('#evEntry a, #caEntry a, #caEvening, #evTools a:not(#evCanada)')
    surprise = event.target.id === 'random'
  })
}

export function beginRoute() {
  pending = null
  clearTimeout(timer)
  skip = first && ['reload','back_forward'].includes(window.performance?.getEntriesByType?.('navigation')?.[0]?.type)
  useCity = first || preset
  first = preset = false
}

export function routeChoice(experience, year, city) {
  if (!skip) choose(experience, surprise ? null : year, useCity ? city : null)
  surprise = false
}
