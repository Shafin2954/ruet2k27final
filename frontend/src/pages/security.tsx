import { PageHeader, Panel } from '@/components/page'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'

const WHO_SEES_WHAT = [
  ['Cases', 'Only cases that involve the bank', 'All'],
  ['What a customer wrote', 'Only its own customers', 'All'],
  ['Stolen money left in an account', 'Only accounts at the bank', 'All'],
  ['Path of the money, and what was frozen', 'For its cases, also at other banks', 'All'],
  ['Freezes', 'Only its own', 'All'],
  ['Notices', 'Its own, and can change them', 'Can read, not change'],
  ['Bank documents', 'Can read its own and the city’s', 'Can read all'],
  ['AI costs', 'Only of its cases', 'All'],
  ['Activity, and approving banks', 'None', 'All'],
]

/** Each claim comes with a way to check it. Don't add one that can't be shown. */
const SAFEGUARDS = [
  {
    claim: 'Nobody gets in without an admin',
    how: 'A new account sees only a waiting page. The server checks the approval on every request, so a suspension works at once.',
    check: 'Suspend a bank on the Banks page, then click anything in its window.',
  },
  {
    claim: 'Phone numbers are never saved',
    how: 'We replace each number in a text with a label before anything reaches our records or logs.',
    check: 'Search the server logs for a phone number that a customer wrote.',
  },
  {
    claim: 'The database has no public door',
    how: 'People reach the data only through our server. Direct access is closed, also for someone who is signed in.',
    check: 'Ask the database’s web address for the cases, with the public key: permission denied.',
  },
  {
    claim: 'No keys in the code',
    how: 'Keys live in the settings of the server. The browser gets only the public sign-in key.',
    check: 'Search the repository. The example file lists names without values.',
  },
  {
    claim: 'Only the city can report an event',
    how: 'Every event must carry the city’s key.',
    check: 'Send an event without it: the answer is 401.',
  },
  {
    claim: 'Every freeze can be explained',
    how: 'Each step keeps its time, reason, bank rule and evidence.',
    check: 'Open any case.',
  },
]

export function SecurityPage() {
  return (
    <>
      <PageHeader title="Security" hint="Who can see what, how the data is protected, and how to check each claim." />
      <div className="space-y-6">
        <Panel title="Who can see what">
          <div className="overflow-x-auto">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Data</TableHead>
                  <TableHead>A bank</TableHead>
                  <TableHead>An admin</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {WHO_SEES_WHAT.map(([data, bank, admin]) => (
                  <TableRow key={data}>
                    <TableCell className="font-medium">{data}</TableCell>
                    <TableCell>{bank}</TableCell>
                    <TableCell>{admin}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </Panel>
        <ul className="grid gap-4 md:grid-cols-2">
          {SAFEGUARDS.map(({ claim, how, check }) => (
            <li key={claim} className="rounded-xl border bg-card p-5 text-sm">
              <h2 className="text-base font-semibold">{claim}</h2>
              <p className="mt-1.5">{how}</p>
              <p className="mt-3 text-muted-foreground">
                <span className="font-medium text-foreground">Check it: </span>
                {check}
              </p>
            </li>
          ))}
        </ul>
      </div>
    </>
  )
}
