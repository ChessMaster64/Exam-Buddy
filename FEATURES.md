# Exam Buddy - PDF-Based Learning Features

## Overview
Exam Buddy now supports PDF-based content generation across all sections. Users can upload PDF documents and the application will use AI-powered RAG (Retrieval-Augmented Generation) to generate personalized study materials.

## Features Implemented

### 1. **Chat Section** (Enhanced)
- **PDF Upload**: Users can upload PDF documents directly in the chat interface
- **Context-Aware Chat**: When a PDF is uploaded, all chat queries are answered based on the PDF content
- **Smart Retrieval**: Uses vector similarity search to find relevant chunks from the PDF
- **Citations**: Shows page references for answers derived from the PDF
- **Fallback**: If no PDF is uploaded, uses the original topic-based chat system

**Location**: `src/app/chat/page.tsx`

### 2. **Quiz/Practice Section** (Enhanced)
- **PDF Upload**: Users can upload PDFs to generate custom quizzes
- **Automated Quiz Generation**: AI generates multiple-choice questions from PDF content
- **Difficulty Levels**: Supports easy, medium, and hard difficulty levels
- **Smart Question Generation**: Questions are contextually relevant to the uploaded material
- **Fallback**: If no PDF is uploaded, uses the original topic-based quiz system

**Location**: `src/app/practice/page.tsx`

### 3. **Flashcards Section** (New)
- **PDF Upload**: Upload PDFs to generate flashcards
- **Automated Flashcard Creation**: AI extracts key concepts and creates question-answer pairs
- **Interactive Cards**: 3D flip animation for an engaging study experience
- **Card Navigation**: Browse through flashcards with previous/next buttons
- **Page References**: Each flashcard shows which page it was derived from

**Location**: `src/app/flashcards/page.tsx`

### 4. **Profile Section** (Enhanced)
- **PDF Document Management**: Central location to manage all uploaded PDFs
- **Upload Hub**: Upload PDFs that can be used across all sections
- **Document Library**: View all uploaded documents with metadata (filename, pages, docId)
- **Quick Actions**: Copy document IDs for reference
- **Progress Tracking**: Original stats remain (quizzes taken, accuracy, streak)

**Location**: `src/app/profile/page.tsx`

## Backend API Endpoints

### PDF Processing Pipeline
The backend implements a complete RAG pipeline:

1. **Text Extraction**: Extracts text from PDFs using pdfminer.six
2. **Chunking**: Splits text into manageable chunks (1000 tokens, 150 overlap)
3. **Embedding**: Creates vector embeddings using hash-based approach
4. **Indexing**: Builds FAISS vector index for similarity search
5. **Retrieval**: Finds relevant chunks for queries

### API Routes

#### `POST /api/upload`
- **Purpose**: Upload and process PDF documents
- **Input**: PDF file (multipart/form-data)
- **Output**: `{ docId: string, pages: number, status: string }`
- **Process**: Extracts text, builds vector index, stores metadata

#### `POST /api/chat`
- **Purpose**: Chat based on uploaded PDF content
- **Input**: `{ docId: string, query: string }`
- **Output**: `{ answer: string, references: [{ pageLabel, snippet, score }] }`
- **Process**: Retrieves relevant chunks, generates answer using Gemini AI

#### `POST /api/quiz`
- **Purpose**: Generate quiz questions from PDF
- **Input**: `{ docId: string, count: number, difficulty: string }`
- **Output**: `{ quiz: [{ question, options, correctAnswer, explanation, pageRef }] }`
- **Process**: Retrieves PDF content, generates questions using Gemini AI

#### `POST /api/flashcards`
- **Purpose**: Generate flashcards from PDF
- **Input**: `{ docId: string, count: number }`
- **Output**: `{ flashcards: [{ front, back, pageRef }] }`
- **Process**: Extracts key concepts, creates question-answer pairs using Gemini AI

## Technology Stack

### Frontend
- **Next.js 14**: React framework with App Router
- **TypeScript**: Type-safe development
- **Tailwind CSS**: Utility-first styling
- **React Hooks**: State management (useState, useEffect, useMemo)

### Backend
- **FastAPI**: Modern Python web framework
- **Google Gemini AI**: LLM for content generation (gemini-1.5-flash-001)
- **pdfminer.six**: PDF text extraction
- **FAISS**: Vector similarity search
- **NumPy**: Numerical operations for embeddings

### Storage
- **Local Filesystem**: PDF storage in `./storage`
- **FAISS Indexes**: Vector indexes in `./data/indexes`
- **SQLite**: Document metadata (optional, primary storage is filesystem)

## User Flow

### Using PDF-Based Chat
1. Navigate to Chat section
2. Click "Click to upload PDF" to select a PDF file
3. Wait for processing (file is uploaded, text extracted, index built)
4. See "PDF ready for chat" confirmation
5. Ask questions in the chat composer
6. Receive answers with page references from the PDF

### Using PDF-Based Quizzes
1. Navigate to Practice section
2. Upload a PDF using the upload area
3. Click "Generate quiz" button
4. Answer the AI-generated questions
5. See immediate feedback with explanations
6. View final score

### Using PDF-Based Flashcards
1. Navigate to Flashcards section
2. Upload a PDF document
3. Enter the number of flashcards to generate (1-20)
4. Click "Generate Flashcards"
5. Study using the flip animation
6. Navigate between cards

### Managing PDFs in Profile
1. Navigate to Profile section
2. Upload PDFs in the "My PDF Documents" section
3. View all uploaded documents with metadata
4. Copy document IDs for future reference

## Configuration

### Environment Variables (Backend)
```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-1.5-flash-001
STORAGE_DIR=./storage
VECTOR_DIR=./data/indexes
SQLITE_PATH=./data/app.db
DB_HOST=your_mysql_host
DB_USER=your_mysql_user
DB_PASS=your_mysql_password
DB_NAME=your_mysql_database
```

### CORS Configuration
Backend allows requests from:
- `http://localhost:3000`
- `http://127.0.0.1:3000`

## Running the Application

### Backend
```powershell
cd exam-backend
python main.py
```
Runs on: `http://127.0.0.1:8000`

### Frontend
```powershell
cd exam-buddy
npm run dev
```
Runs on: `http://localhost:3000`

## Navigation Structure

The application now has four main sections:
1. **Chat** - AI-powered chat with PDF support
2. **Flashcards** - AI-generated flashcards from PDFs (NEW)
3. **Practice** - Quiz generation from PDFs or topics
4. **Profile** - User progress and PDF management

## Key Benefits

✅ **Personalized Learning**: Study materials generated from your own PDFs
✅ **AI-Powered**: Uses Google's Gemini 1.5 for intelligent content generation
✅ **Multi-Modal**: Chat, quiz, and flashcard formats for varied learning
✅ **Smart Retrieval**: RAG ensures answers are grounded in source material
✅ **Interactive UI**: Modern, responsive design with smooth animations
✅ **Seamless Integration**: PDF features work alongside existing topic-based system

## Future Enhancements (Potential)

- [ ] PDF highlighting for answer sources
- [ ] Multi-PDF comparison and cross-referencing
- [ ] Export flashcards to Anki format
- [ ] Save and share quiz templates
- [ ] Advanced search across all uploaded PDFs
- [ ] PDF annotation and note-taking
- [ ] Spaced repetition algorithm for flashcards
- [ ] Progress tracking for PDF-based activities
