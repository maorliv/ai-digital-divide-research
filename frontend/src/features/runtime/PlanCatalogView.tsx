import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Card from '@mui/material/Card';
import CardActions from '@mui/material/CardActions';
import CardContent from '@mui/material/CardContent';
import Dialog from '@mui/material/Dialog';
import DialogContent from '@mui/material/DialogContent';
import DialogTitle from '@mui/material/DialogTitle';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import Stack from '@mui/material/Stack';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import { useState } from 'react';
import type { components } from '../../shared/api/index.ts';

type MobilePlanContent = components['schemas']['MobilePlanContent'];
type MobilePlanOffer = components['schemas']['MobilePlanOffer'];

type TabKey = 'plan_details' | 'domestic_browsing' | 'clarifications' | 'countries';

/** Fixed order and fixed Hebrew labels of the four tabs (16.1). */
const TABS: readonly { key: TabKey; label: string }[] = [
  { key: 'plan_details', label: 'פרטי החבילה' },
  { key: 'domestic_browsing', label: 'גלישה בארץ' },
  { key: 'clarifications', label: 'הבהרות' },
  { key: 'countries', label: 'מדינות' },
];

export const EMPTY_TAB_TEXT = 'אין מידע להצגה בלשונית זו.';

function TextBlock({ value }: { value: string }) {
  return (
    <Typography component="div" dir="auto" sx={{ whiteSpace: 'pre-wrap' }}>
      {value}
    </Typography>
  );
}

function TabPanel({ offer, tab }: { offer: MobilePlanOffer; tab: TabKey }) {
  const tabs = offer.tabs;
  if (tab === 'countries') {
    const countries = tabs?.countries ?? [];
    if (countries.length === 0) {
      return <TextBlock value={EMPTY_TAB_TEXT} />;
    }
    // A plain scrollable list: no search, filter or letter-range control (16.2).
    // Focusable so that keyboard users can scroll it.
    return (
      <List
        dense
        tabIndex={0}
        aria-label="רשימת מדינות"
        sx={{ maxHeight: 240, overflowY: 'auto' }}
      >
        {countries.map((country, index) => (
          <ListItem key={`${index}-${country}`} dir="auto">
            {country}
          </ListItem>
        ))}
      </List>
    );
  }
  const text = tabs?.[tab] ?? '';
  return <TextBlock value={text === '' ? EMPTY_TAB_TEXT : text} />;
}

function OfferDialog({
  offer,
  id,
  open,
  onClose,
}: {
  offer: MobilePlanOffer;
  id: string;
  open: boolean;
  onClose: () => void;
}) {
  // Local state only: nothing here is sent, stored or recorded (16.3).
  const [tab, setTab] = useState<TabKey>('plan_details');
  const titleId = `${id}-title`;
  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm" aria-labelledby={titleId}>
      <DialogTitle id={titleId} dir="auto">
        {offer.plan_name}
      </DialogTitle>
      <DialogContent>
        <Tabs
          value={tab}
          onChange={(_event, value: TabKey) => setTab(value)}
          variant="scrollable"
          aria-label="פרטי החבילה"
        >
          {TABS.map(({ key, label }) => (
            <Tab
              key={key}
              value={key}
              label={label}
              id={`${id}-tab-${key}`}
              aria-controls={`${id}-panel`}
            />
          ))}
        </Tabs>
        <Box
          role="tabpanel"
          id={`${id}-panel`}
          aria-labelledby={`${id}-tab-${tab}`}
          sx={{ pt: 2 }}
        >
          <TabPanel offer={offer} tab={tab} />
        </Box>
      </DialogContent>
      <Box sx={{ p: 2 }}>
        <Button variant="outlined" onClick={onClose}>
          סגירה
        </Button>
      </Box>
    </Dialog>
  );
}

function OfferCard({ offer, index }: { offer: MobilePlanOffer; index: number }) {
  const [open, setOpen] = useState(false);
  const id = `offer-${index}`;
  return (
    <Card variant="outlined" component="section" aria-label={offer.plan_name}>
      <CardContent>
        <Stack spacing={1}>
          <Typography variant="body2" color="text.secondary" dir="auto">
            {offer.company}
          </Typography>
          <Typography variant="h2" component="h2" dir="auto">
            {offer.plan_name}
          </Typography>
          <TextBlock value={offer.marketing_text} />
          <Typography dir="auto">{offer.data_allowance}</Typography>
          <Typography dir="auto">{offer.advertised_price}</Typography>
        </Stack>
      </CardContent>
      <CardActions>
        {/* The label implies no purchase or selection (16.1). */}
        <Button variant="outlined" onClick={() => setOpen(true)}>
          פרטים נוספים
        </Button>
      </CardActions>
      <OfferDialog offer={offer} id={id} open={open} onClose={() => setOpen(false)} />
    </Card>
  );
}

/** The two offers in stored order; no answer or selection control exists here. */
export function PlanCatalogView({ content }: { content: MobilePlanContent }) {
  return (
    <Stack spacing={2}>
      {content.offers.map((offer, index) => (
        <OfferCard key={index} offer={offer} index={index} />
      ))}
    </Stack>
  );
}
