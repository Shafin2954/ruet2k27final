import { Background, Controls, MarkerType, ReactFlow, type Edge, type Node } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { useMemo } from 'react'
import { cityClock, taka } from '@/lib/format'
import type { Freeze, MoneyMapData } from '@/lib/types'

const COLUMN = 225
const ROW = 100

/** Who sent the stolen money to whom. Columns are steps away from the victim. */
export function MoneyMap({ map, freezes }: { map: MoneyMapData; freezes: Freeze[] }) {
  const { nodes, edges } = useMemo(() => layOut(map, freezes), [map, freezes])
  return (
    <div className="h-80 w-full">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        className="light"
        fitView
        fitViewOptions={{ maxZoom: 1, padding: 0.06 }}
        nodesConnectable={false}
        proOptions={{ hideAttribution: true }}
      >
        <Background gap={20} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}

function layOut(map: MoneyMapData, freezes: Freeze[]): { nodes: Node[]; edges: Edge[] } {
  const hops = (map.hops ?? []).map((hop) => ({ ...hop, to: hop.to ?? `Unknown (${hop.to_bank})` }))
  const holdings = new Map((map.holdings ?? []).map((holding) => [holding.account_id, holding]))
  const depth = new Map<string, number>()
  for (const hop of hops) {
    if (!depth.has(hop.sender)) depth.set(hop.sender, 0)
    if (!depth.has(hop.to)) depth.set(hop.to, (depth.get(hop.sender) ?? 0) + 1)
  }
  const last = Math.max(0, ...[...depth.entries()].filter(([id]) => id !== 'CASH').map(([, d]) => d))
  if (depth.has('CASH')) depth.set('CASH', last + 1)

  const arrived = new Map<string, string>()
  for (const hop of hops) if (!arrived.has(hop.to)) arrived.set(hop.to, cityClock(hop.at))

  const filled: Record<number, number> = {}
  const nodes = [...depth.entries()].map(([id, column]): Node => {
    const row = (filled[column] = (filled[column] ?? -1) + 1)
    const holding = holdings.get(id)
    const frozen = freezes
      .filter((f) => f.account_id === id && f.status !== 'LAPSED' && f.status !== 'RELEASED')
      .reduce((sum, f) => sum + f.amount, 0)
    const look = id === 'CASH' ? 'cash' : map.roles?.[id] === 'CRIMINAL_USE' ? 'criminal' : column === 0 ? 'victim' : 'other'
    return {
      id,
      position: { x: column * COLUMN, y: row * ROW },
      className: `money-node money-${frozen ? 'frozen' : look}`,
      data: {
        label: (
          <div className="text-left">
            <p className="font-mono text-xs font-semibold">{id === 'CASH' ? 'Taken out as cash' : id}</p>
            <p className="mt-0.5 text-[11px] opacity-80">
              {frozen
                ? `${taka(frozen)} frozen`
                : holding
                  ? holding.still_there === null
                    ? 'At another bank'
                    : `${taka(holding.still_there)} still there`
                  : column === 0
                    ? 'Customer'
                    : 'Gone'}
            </p>
            {arrived.has(id) && <p className="text-[11px] opacity-80">since {arrived.get(id)}</p>}
          </div>
        ),
      },
      sourcePosition: 'right' as Node['sourcePosition'],
      targetPosition: 'left' as Node['targetPosition'],
    }
  })
  const edges = hops.map((hop): Edge => ({
    id: hop.ref,
    source: hop.sender,
    target: hop.to,
    label: taka(hop.amount),
    markerEnd: { type: MarkerType.ArrowClosed },
  }))
  return { nodes, edges }
}
