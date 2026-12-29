/**
 * HomeData's quotes for a wait: thrift, a shut window, a locked door, a
 * light put out, and a watch kept. The scroller that shows them is
 * @tollbooth-dpyc/web's QuoteScroller. These are the site's own set, inline
 * so a loading screen never itself fails on a network hiccup.
 *
 * Every line was checked against Wikiquote, Wikisource, Founders Online or
 * Project Gutenberg. Proverbs are credited as proverbs. "A penny saved is a
 * penny earned" is a later paraphrase and is not used.
 */

import type { Quote } from "@tollbooth-dpyc/web";

export const QUOTES: ReadonlyArray<Quote> = [
  { text: "A penny saved is two pence clear.", author: "Benjamin Franklin" },
  { text: "A penny saved is a penny got.", author: "Benjamin Franklin" },
  { text: "Save and have.", author: "Benjamin Franklin" },
  { text: "Every little makes a mickle.", author: "Benjamin Franklin" },
  { text: "Beware of little expenses; a small leak will sink a great ship.", author: "Benjamin Franklin" },
  { text: "If you would be wealthy, think of saving as well as of getting.", author: "Benjamin Franklin" },
  { text: "Rather go to bed supperless than rise in debt.", author: "Benjamin Franklin" },
  { text: "He that goes a borrowing goes a sorrowing.", author: "Benjamin Franklin" },
  { text: "For age and want, save while you may; no morning sun lasts a whole day.", author: "Benjamin Franklin" },
  { text: "Buy what thou hast no need of, and ere long thou shalt sell thy necessaries.", author: "Benjamin Franklin" },
  { text: "A fat kitchen makes a lean will.", author: "Benjamin Franklin" },
  { text: "Always taking out of the meal-tub, and never putting in, soon comes to the bottom.", author: "Benjamin Franklin" },
  { text: "When the well is dry, they know the worth of water.", author: "Benjamin Franklin" },
  { text: "It is easier to build two chimneys than to keep one in fuel.", author: "Benjamin Franklin" },
  { text: "Make no expense but to do good to others or yourself; i.e. waste nothing.", author: "Benjamin Franklin" },
  { text: "Distrust and caution are the parents of security.", author: "Benjamin Franklin" },
  { text: "A little neglect may breed great mischief.", author: "Benjamin Franklin" },
  { text: "Want of care does us more damage than want of knowledge.", author: "Benjamin Franklin" },
  { text: "The eye of the master will do more work than both his hands.", author: "Benjamin Franklin" },
  {
    text: "Punch-coal, cut candle, and set brand on end, is neither good housewife nor good housewife's friend.",
    author: "Benjamin Franklin",
  },
  {
    text: "Annual income twenty pounds, annual expenditure nineteen nineteen and six, result happiness.",
    author: "Charles Dickens",
  },
  { text: "Take care of the pence, for the pounds will take care of themselves.", author: "Lord Chesterfield" },
  { text: "Waste not, want not.", author: "English proverb" },
  { text: "Willful waste makes woeful want.", author: "English proverb" },
  { text: "A stitch in time saves nine.", author: "English proverb" },
  { text: "Penny wise, pound foolish.", author: "English proverb" },
  { text: "Safe bind, safe find.", author: "English proverb" },
  {
    text: "For want of a nail the shoe is lost, for want of a shoe the horse is lost, for want of a horse the rider is lost.",
    author: "English proverb",
  },
  { text: "When the steed is stolen, shut the stable door.", author: "English proverb" },
  { text: "Forewarned is forearmed.", author: "English proverb" },
  { text: "There is treasure to be desired and oil in the dwelling of the wise.", author: "Proverbs 21:20" },
  { text: "A prudent man foreseeth the evil, and hideth himself.", author: "Proverbs 22:3" },
  { text: "Go to the ant, thou sluggard; consider her ways, and be wise.", author: "Proverbs 6:6" },
  {
    text: "If the goodman of the house had known in what watch the thief would come, he would have watched, and would not have suffered his house to be broken up.",
    author: "Matthew 24:43",
  },
  { text: "Be sober, be vigilant.", author: "1 Peter 5:8" },
  { text: "Watch ye therefore: for ye know not when the master of the house cometh.", author: "Mark 13:35" },
  { text: "The condition upon which God hath given liberty to man is eternal vigilance.", author: "John Philpot Curran" },
  { text: "Lock up my doors.", author: "William Shakespeare" },
  { text: "Shut doors after you. Fast bind, fast find.", author: "William Shakespeare" },
  { text: "Stop my house's ears, I mean my casements.", author: "William Shakespeare" },
];
