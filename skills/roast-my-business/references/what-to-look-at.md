# What to look at

Look first, judge second. Write down what is there and count it: how many, on which screen, under which post. "The page is confusing" is an opinion. "The first price is on the third screen" is a finding.

## The shop window

Phone first (about 390 x 844), then a computer. Look as a stranger who has five seconds.

1. **The first screen.** What is sold? What does it cost? Can I buy without looking for the button? What covers the page before I have seen anything?
2. **How far to the first product and to the first price?** Count the screens.
3. **What comes first?** Compare it with the findings: does the page lead with what earns, or with what people send back?
4. **The words.** Do they name the thing, or a feeling? Would they fit a perfume just as well?
5. **The photos.** Same light, same background, same crop? Is there one that shows the size, or the thing in use?
6. **A product page.** Price, delivery cost, delivery time, returns: are they there before the cart?
7. **Old things.** A sale that ended, an empty category, a dead link, a product that cannot be bought.
8. **Reviews.** What is the lowest score that is shown with pride?

## The posts

The last nine posts, the profile line and the best post with its comments.

1. **Count the kinds.** How many shout "buy", how many show the thing, how many show it in use, how many are only words?
2. **Which post did people like far more than the others?** What is on it? Was it ever done again?
3. **Questions without a reply.** Count them. "Where can I buy this?" without an answer is the most expensive line on the page.
4. **The profile line.** Does it say what is sold? Where does the link go?
5. **The gap.** When was the last post?

Never guess numbers that are not shown, such as reach or visits. If likes are hidden, say nothing about likes.

## A blog without a shop

Read the front page, the list of all posts with their dates, and the last nine posts from beginning to end.

1. **The rhythm.** Write down the date of each of the last nine posts. What is the longest gap? How many days since the last one? Does the page still promise "every week"?
2. **The topics.** One word for each of the nine. How many different ones? Which one does the front page promise, and how many posts are about it?
3. **The headlines.** How many say what the reader gets? How many could stand over any other post? Quote one, word for word.
4. **The beginning.** How many sentences until the post says what it is about? Count them in three posts.
5. **The end.** Is there anything to do next: another post, a letter to subscribe to, a question? How many posts simply stop?
6. **What people read.** Only if the owner has numbers: a list of visits for each post, as a file or a screenshot. Name that file as the `source`. Which post is read most, when was it written, and was there ever a second one about it? No numbers, no word about readers.

Posts belong to `part` `posts`, the front page to `window`. Build the page with `--blog "Name"` instead of `--shop`.

## Join the places

Go through the findings from the numbers once more and ask of each product: where is it in the window, and is it in the posts?

- The loved post shows a product that is nearly sold out.
- The front page praises the product people send back.
- The best earner is last on the page and in none of the posts.
- Every post shouts about a sale, and the sale is the week that earned the least.
- Free delivery is hidden, although the shop pays a lot for it.

## Pictures on the page

Take PNG or JPEG screenshots, save them in the results folder and name them in `seen.json`. On the page show a small piece of one, with the pen around the thing you talk about.

**Names and faces of strangers do not belong on the page.** Save a cut copy of the screenshot without them and use that one, with any picture tool you have (on a Mac `sips -c HEIGHT WIDTH --cropOffset TOP LEFT in.png --out cut.png`). No tool? Ask the owner for a cut screenshot, or leave the picture out. `crop` in `roast.json` is not enough: it only hides the edges, the whole picture stays inside the file.
