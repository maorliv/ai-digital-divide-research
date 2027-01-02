import Box from '@mui/material/Box';
import Button from '@mui/material/Button';
import Card from '@mui/material/Card';
import CardActions from '@mui/material/CardActions';
import CardContent from '@mui/material/CardContent';
import Dialog from '@mui/material/Dialog';
import DialogActions from '@mui/material/DialogActions';
import DialogContent from '@mui/material/DialogContent';
import DialogTitle from '@mui/material/DialogTitle';
import Divider from '@mui/material/Divider';
import List from '@mui/material/List';
import ListItem from '@mui/material/ListItem';
import Stack from '@mui/material/Stack';
import Tab from '@mui/material/Tab';
import Tabs from '@mui/material/Tabs';
import Typography from '@mui/material/Typography';
import { useState } from 'react';
import type { components } from '../../shared/api/index.ts';
import { participantFocusRing } from '../../shared/theme/index.ts';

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

const focusVisible = { '&:focus-visible': { outline: participantFocusRing, outlineOffset: 2 } };

function TextBlock({ value }: { value: string }) {
  return (
    <Typography
      component="div"
      dir="auto"
      sx={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}
    >
      {value}
    </Typography>
  );
}

function countriesOf(offer: MobilePlanOffer): string[] {
  return offer.tabs?.countries ?? [];
}

function TabPanel({ offer, tab }: { offer: MobilePlanOffer; tab: TabKey }) {
  const tabs = offer.tabs;
  if (tab === 'countries') {
    const countries = countriesOf(offer);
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
        sx={{
          maxHeight: 240,
          overflowY: 'auto',
          border: 1,
          borderColor: 'divider',
          borderRadius: 1,
          ...focusVisible,
        }}
      >
        {countries.map((country, index) => (
          <ListItem key={`${index}-${country}`} sx={{ overflowWrap: 'anywhere' }}>
            <bdi>{country}</bdi>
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
  // A panel of text gets a tab stop so it can be reached and scrolled; a list has its own.
  const panelHasOwnStop = tab === 'countries' && countriesOf(offer).length > 0;
  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm" aria-labelledby={titleId}>
      <DialogTitle id={titleId} sx={{ pb: 1, overflowWrap: 'anywhere' }}>
        <bdi>{offer.plan_name}</bdi>
      </DialogTitle>
      <Tabs
        value={tab}
        onChange={(_event, value: TabKey) => setTab(value)}
        variant="scrollable"
        allowScrollButtonsMobile
        aria-label="פרטי החבילה"
        sx={{ px: { xs: 1, sm: 2 }, borderBottom: 1, borderColor: 'divider' }}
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
      <DialogContent sx={{ minHeight: 200 }}>
        <Box
          role="tabpanel"
          id={`${id}-panel`}
          aria-labelledby={`${id}-tab-${tab}`}
          tabIndex={panelHasOwnStop ? undefined : 0}
          sx={{ borderRadius: 1, ...focusVisible }}
        >
          <TabPanel offer={offer} tab={tab} />
        </Box>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2.5, pt: 1 }}>
        <Button variant="outlined" onClick={onClose}>
          סגירה
        </Button>
      </DialogActions>
    </Dialog>
  );
}

function OfferCard({ offer, index }: { offer: MobilePlanOffer; index: number }) {
  const [open, setOpen] = useState(false);
  const id = `offer-${index}`;
  return (
    <Card variant="outlined" component="section" aria-label={offer.plan_name}>
      <CardContent sx={{ p: { xs: 2, sm: 3 }, pb: { xs: 2, sm: 2 } }}>
        <Stack spacing={1.5}>
          <Stack spacing={0.5}>
            <Typography variant="body2" color="text.secondary" sx={{ overflowWrap: 'anywhere' }}>
              <bdi>{offer.company}</bdi>
            </Typography>
            <Typography variant="h2" component="h2" sx={{ overflowWrap: 'anywhere' }}>
              <bdi>{offer.plan_name}</bdi>
            </Typography>
          </Stack>
          <TextBlock value={offer.marketing_text} />
          <Divider />
          {/* Both values get the same weight, so the card favors none of its fields. */}
          <Stack
            direction="row"
            useFlexGap
            spacing={3}
            divider={<Divider orientation="vertical" flexItem />}
            sx={{ flexWrap: 'wrap', fontVariantNumeric: 'tabular-nums' }}
          >
            <Typography sx={{ overflowWrap: 'anywhere' }}>
              <bdi>{offer.data_allowance}</bdi>
            </Typography>
            <Typography sx={{ overflowWrap: 'anywhere' }}>
              <bdi>{offer.advertised_price}</bdi>
            </Typography>
          </Stack>
        </Stack>
      </CardContent>
      <CardActions sx={{ px: { xs: 2, sm: 3 }, pb: { xs: 2, sm: 3 }, pt: 0 }}>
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
